"""Build the answers of ``open`` and ``brief`` and the context of a delegated assignment."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping, Sequence

from ..errors import KernelError
from ..extensions.contracts import operation_contract
from ..io import yaml
from ..project.tree import Instance, Project
from ..schema import Contract
from ..storage.api import StorageService
from .bindings import PRIORITY, instruction_layers, route_additions, route_guidance
from .caller import CALLER_PRIORITY, note_rules, project_text
from .document import Context, Document, Opening, TextOrigin, fenced_value, fenced_yaml
from .entry import (
    EntryText, entry_texts, instance_rules, project_instructions, repository_rules, rule_entry, user_rule_section,
)
from .inputs import Brief, Mode, resolve_brief, system_values
from .maps import require_notes
from .parts import Owner, Part, expand
from .providers import Opened, Scope, slot_name
from .routing import Extensions, ResolvedSkill, Router
from .sources import Sources, facts_text
from .state import PartTexts

if TYPE_CHECKING:
    from ..api import Kernel

_ORIGINS = {"caller": "From the caller", "system": "Filled by FlowKit", "instance": "Settings of the instance",
            "default": "Default settings of the extension"}


def resolve_inputs(storage: StorageService, target: ResolvedSkill, inputs: Mapping[str, Any] | None, *,
                   mode: Mode) -> Brief:
    """Resolve the brief of a skill at the end of a route.

    ``inputs`` are the values of the caller or of an assignment; ``None`` asks for a preview.
    """
    brief = resolve_brief(
        target.inputs, inputs, system=system_values(storage.root, target.instance, target.caller, mode),
        settings=target.instance.config.settings if target.instance else {}, required=target.required_inputs,
        label=f"{target.address} inputs")
    require_notes(storage, target.inputs, brief.of("caller"), target.caller or target.instance)
    return brief


class _Builder:
    """One answer about one project."""

    def __init__(self, kernel: Kernel, project: Project, session: str, *, cwd: Path | None,
                 received: Mapping[str, str], limit_bytes: int | None) -> None:
        self.kernel = kernel
        self.project = project
        self.storage = kernel.open_storage(project)
        self.state = kernel.open_state(self.storage)
        self.session = session
        self.sources = Sources(project, kernel.approvals, cwd)
        self.extensions = Extensions(project, kernel.store, kernel.approvals, kernel.user.config)
        self.router = Router(project, self.extensions)
        self.texts = PartTexts(kernel.providers, self.state)
        self.document = Document(received, limit_bytes)
        # Texts of entries that an answer without entries may give in another place.
        self.known: dict[str, EntryText] = {}

    def _scope(self, instance: Instance | None, skill: ResolvedSkill | None = None, work: str | None = None, *,
               requested: bool) -> Scope:
        return Scope(self.project, self.storage, self.state, self.sources, self.extensions, self.texts,
                     instance, skill, work, requested)

    def provide(self, *, instance: Instance | None = None, skill: ResolvedSkill | None = None,
                work: str | None = None, requested: bool = True) -> None:
        """Let every registered area add its sections for a scope."""
        self.kernel.providers.add_to(self.document, self.kernel, self.session,
                                     self._scope(instance, skill, work, requested=requested))

    def entries(self, instance: Instance | None, *, requested: bool) -> None:
        """Give the project entry and, when there is one, the entry of the instance."""
        if requested:
            self.document.entry = (Opening(instance=instance.address, skill=None, extension=instance.extension.ref)
                                   if instance else Opening(instance=None, skill=None))
        self.provide(requested=requested and instance is None)
        if instance is not None:
            self.provide(instance=instance, requested=requested)

    def recognise_entries(self, instance: Instance | None) -> None:
        """Get to know the texts of the entries, so that those this answer gives count as delivered."""
        for place in (None, instance) if instance else (None,):
            try:
                found = entry_texts(self._scope(place, requested=False))
            except KernelError:
                continue  # The entry cannot be read now. The skill may do without it; at worst a text comes twice.
            for text, entry in found.items():
                self.known.setdefault(text, entry)

    def delegation(self, parts: Sequence[Part], target: ResolvedSkill, brief: Brief) -> None:
        """Give an executor the context its skill asks for, but for texts of entries that it has."""
        for part in parts:
            text = self.texts.text(part, target.instance, brief.values, target.inputs.schema)
            entry = self.known.get(text.strip("\n"))
            if entry is None:
                self.document.add(part.name, text, origin=replace(part.origin or target.owner.origin,
                                                                 skill=target.name))
            else:
                self.document.add(part.name, entry.section, slot=entry.slot,
                                  origin=entry.origin or part.origin or target.owner.origin)

    def parts(self, parts: Sequence[Part], owner: Owner, values: Mapping[str, Any], schema: dict,
              *, skill: str) -> None:
        for part in parts:
            entry = self._entry(part)
            self.document.add(part.name, self.texts.text(part, owner.instance, values, schema),
                              slot=entry.slot if entry else "", stands_for=entry.section if entry else "",
                              origin=replace(part.origin or owner.origin, skill=skill))

    def _entry(self, part: Part) -> EntryText | None:
        if part.entry is not None:
            return EntryText(*part.entry, part.origin)
        return None

    def _is_told(self, part: Part) -> bool:
        entry = self._entry(part)
        return entry is not None and self.document.has(entry.slot, entry.section)

    def external_caller(self, target: ResolvedSkill, *, include_project_instructions: bool = False,
                        facts: Mapping[str, str] | None = None) -> None:
        """Set out where an external skill works, adding project instructions outside the project entry."""
        caller = target.caller
        if caller is None or target.instance is not None:
            return
        if include_project_instructions:
            scope = self._scope(None, requested=False)
            if instructions := project_instructions(scope):
                slot = slot_name(scope, "context", instructions.slot)
                self.document.add("instructions", instructions.text, slot=slot, origin=TextOrigin(self.project.core.ref))
        origin = TextOrigin(caller.extension.ref, caller.address)
        self.document.add("caller project", project_text(self.storage, caller, facts),
                          slot=f"{caller.address}:caller:project", origin=origin)

    def _caller_rules(self, target: ResolvedSkill) -> None:
        caller = target.caller
        if caller is None or target.instance is not None:
            return
        scope = self._scope(caller, requested=False)
        owner = Owner(caller.extension, caller, self.extensions.user_rules(caller.extension))
        if user := user_rule_section(owner):
            self.document.add("user rules", f"#{user.text}", slot=user.delivery_slot, stands_for=user.text,
                              origin=user.origin)
        if rules := instance_rules(scope, caller):
            title = f"### Rules of the calling instance `{caller.address}`"
            _, _, body = rules.text.partition("\n")
            entry = rule_entry(caller, rules)
            self.document.add("rules", f"{title}\n{body}", slot=entry.slot, stands_for=entry.section,
                              origin=entry.origin)
        if repository := repository_rules(scope, caller):
            entry = rule_entry(caller, repository)
            self.document.add("repository", f"#{repository.text}", slot=entry.slot, stands_for=entry.section,
                              origin=entry.origin)
        if notes := note_rules(owner, self.sources, target.caller_skill):
            slot = f"{caller.address}:caller:write-note:{target.caller_skill or ''}"
            self.document.add("core.write_note", notes, slot=slot,
                              origin=TextOrigin(caller.extension.ref, caller.address, target.caller_skill))

    def skill(self, target: ResolvedSkill, brief: Brief, *, additions: Sequence[Part], include_rules: bool,
              assignment: str | None, work: str | None) -> None:
        """Give everything an executor needs to carry out a skill."""
        self.document.opened = Opened(target, work)
        instance = target.instance or target.caller
        origin = TextOrigin(target.owner.extension.ref, instance.address if instance else None, target.name)
        self.document.add(target.address, f"# {target.address}\n\n{target.declaration['description']}", origin=origin)
        self.brief(brief, origin)
        self.contracts(target.inputs, target.outputs, required=target.required_inputs, origin=origin)
        priority = CALLER_PRIORITY if target.caller is not None and target.instance is None else PRIORITY
        self.document.add("instructions", f"## Instructions\n\n{priority}", origin=origin)
        for layer in instruction_layers(target, self.sources, additions=additions, include_rules=include_rules):
            if all(map(self._is_told, layer.parts)):
                continue
            self.document.add(layer.title, f"### {layer.title}")
            self.parts(layer.parts, target.owner, brief.values, target.inputs.schema, skill=target.name)
        self._caller_rules(target)
        if assignment:
            self.document.add("assignment instructions", f"### From the assignment\n\n{assignment}", origin=origin)
        for alias in (*target.declaration["use"], *target.rules.use):
            self.use(target, alias, brief)
        for name in target.declaration["operations"]:
            self.operation(target.owner, name, title=f"## operation.{name} · `call {target.owner.address} {name}`")
        self.provide(instance=target.instance, skill=target, work=work)

    def brief(self, brief: Brief, origin: TextOrigin) -> None:
        chunks = [f"{title}:\n\n{fenced_value(values)}" for source, title in _ORIGINS.items()
                  if (values := brief.of(source))]  # type: ignore[arg-type]
        if brief.missing:
            chunks.append("Required and not supplied yet: " + _codes(brief.missing) + ".")
        self.document.add("brief", "## Brief\n\n" + ("\n\n".join(chunks) or "Nothing was supplied."), origin=origin)

    def contracts(self, inputs: Contract, outputs: Contract, *, required: Sequence[str] = (), level: str = "##",
                  result_fields: bool = True, origin: TextOrigin | None = None) -> None:
        """Show both contracts as their author wrote them, with what the text does not say."""
        notes = []
        if inputs.system:
            notes.append(f"Filled by FlowKit, do not pass: {_codes(inputs.system)}.")
        if required:
            notes.append(f"Required on this route: {_codes(required)}.")
        self.document.add("inputs", "\n\n".join([f"{level} Inputs", fenced_yaml(inputs.text), *notes]), origin=origin)
        notes = []
        if yaml.load(outputs.text).get("system"):
            notes.append("Leave out the fields under `system`.")
        if result_fields:
            notes.append("A result may also have `brief` (the brief actually used), `assumptions` and "
                         "`open_questions` (lists of texts).")
        self.document.add("outputs", "\n\n".join([f"{level} Outputs", fenced_yaml(outputs.text), *notes]), origin=origin)

    def use(self, caller: ResolvedSkill, alias: str, brief: Brief) -> None:
        """Show how to call another skill from this one; its instructions stay with its executor."""
        address = f"{caller.address}.{alias}"
        title = f"## use.{alias} · `{address}`"
        try:
            target = self.router.resolve(address, caller.caller)
        except KernelError as exc:
            # A route may lead to an instance or extension that is broken or switched off here.
            self.document.add(address, f"{title}\n\nNot available: {exc.message}")
            return
        self.document.add(address, f"{title}\n\n{target.declaration['description']}")
        self.contracts(target.inputs, target.outputs, required=target.required_inputs, level="###")
        if alias in caller.declaration["use"]:
            guidance = route_guidance(target.routes[-1], self.sources)
            self.parts(guidance, caller.owner, brief.values, caller.inputs.schema, skill=caller.name)

    def operation(self, owner: Owner, name: str, *, title: str) -> None:
        """Show the contracts of an operation; its code stays out of the answer."""
        extension = owner.extension
        self.document.add(name, f"{title}\n\n{extension.operations[name]['description']}")
        inputs, outputs = (operation_contract(extension, name, key, self.project.core) for key in ("inputs", "outputs"))
        self.contracts(inputs, outputs, level="###", result_fields=False)


def _codes(names: Any) -> str:
    return ", ".join(f"`{name}`" for name in names)


def _is_skill(project: Project, address: str) -> bool:
    return address.startswith("ext:") or project.split(address)[1] != ""


def _check_work(kernel: Kernel, target: ResolvedSkill, work: str | None) -> None:
    if work is None:
        return
    if target.instance is None:
        raise KernelError("invalid_request", "A single call without an instance has no works.", address=target.address)
    if not kernel.providers.handles_work:
        raise KernelError("not_implemented", "Opening a skill with a work is not available yet.", work=work)


def open_context(kernel: Kernel, project: Project, session: str, address: str | None = None, *,
                 inputs: Mapping[str, Any] | None = None, caller: str | None = None, work: str | None = None,
                 cwd: Path | None = None, received: Mapping[str, str] | None = None, limit_bytes: int | None = None,
                 mode: Mode = "human", instructions: str | None = None) -> Context:
    """Open the project, an instance or a skill.

    ``caller`` is the address of the instance that asks for the skill. ``received`` holds the
    slots the session is known to have; what was asked for is given in any case. An assignment
    that its own session executes gives its ``instructions`` and the ``mode`` ``agent``.
    """
    builder = _Builder(kernel, project, session, cwd=cwd, received=received or {}, limit_bytes=limit_bytes)
    if address is None or not _is_skill(project, address):
        if inputs is not None or caller is not None or work is not None:
            raise KernelError("invalid_request", "Inputs, from and work need the address of a skill.", address=address)
        builder.entries(project.instance(address) if address else None, requested=True)
        return builder.document.finish()

    target = builder.router.resolve(address, project.instance(caller) if caller else None)
    _check_work(kernel, target, work)
    brief = resolve_inputs(builder.storage, target, inputs, mode=mode)
    builder.entries(target.instance, requested=False)
    builder.external_caller(target)
    builder.skill(target, brief, additions=route_additions(target, builder.sources), include_rules=True,
                  assignment=instructions, work=work)
    return builder.document.finish()


def brief_context(kernel: Kernel, project: Project, session: str, address: str, *, caller: str | None = None,
                  limit_bytes: int | None = None) -> Context:
    """Show how to call a skill or an operation: description, contracts and extra requirements."""
    builder = _Builder(kernel, project, session, cwd=None, received={}, limit_bytes=limit_bytes)
    origin = project.instance(caller) if caller else None
    owner, name = builder.router.locate(address, origin)
    if name in owner.extension.operations:
        builder.operation(owner, name, title=f"# {address}")
        return builder.document.finish()
    if not name:
        raise KernelError("invalid_request", "Name a skill or an operation.", address=address)
    target = builder.router.resolve(address, origin)
    builder.document.add(address, f"# {address}\n\n{target.declaration['description']}")
    builder.contracts(target.inputs, target.outputs, required=target.required_inputs)
    return builder.document.finish()


def compose_delegated(kernel: Kernel, project: Project, session: str, address: str, *, inputs: Mapping[str, Any],
                      instructions: str | None = None, caller: str | None = None,
                      caller_additions: Sequence[Part] | None = None, caller_facts: Mapping[str, str] | None = None,
                      work: str | None = None, cwd: Path | None = None, received: Mapping[str, str] | None = None,
                      limit_bytes: int | None = None) -> Context:
    """Build everything the executor of an assignment gets in a session of its own.

    The executor has none of the entries its caller has seen, so the answer holds the
    ``delegation.context`` of the skill, the facts about the project the caller works on, and
    the skill with all rules that apply to it. Texts that entries hold too are remembered as parts of
    these and left out when the session has ``received`` them.

    ``inputs`` and ``instructions`` come from the assignment. ``caller`` is the instance that
    gave it. ``caller_additions`` are the instructions its route adds and ``caller_facts`` its
    ``project`` facts (``code``, ``docs``, ``rules``); by default both are taken from the route
    in ``address`` (:func:`route_additions`) and the calling instance as they are now. A one-off
    skill also gets the project guidance of the calling instance.
    """
    builder = _Builder(kernel, project, session, cwd=cwd, received=received or {}, limit_bytes=limit_bytes)
    target = builder.router.resolve(address, project.instance(caller) if caller else None)
    _check_work(kernel, target, work)
    brief = resolve_inputs(builder.storage, target, inputs, mode="agent")
    builder.recognise_entries(target.instance)
    delegation = target.declaration.get("delegation")
    if delegation:
        parts = expand(target.owner, [delegation["context"]], builder.sources,
                       where=f"{target.endpoint} delegation context")
        builder.delegation(parts, target, brief)
    if target.instance is None:
        builder.external_caller(target, include_project_instructions=True, facts=caller_facts)
    else:
        if caller_facts is None:
            caller_facts = {key: str(path) for key, path in target.caller.facts.items()} if target.caller else {}
        if caller_facts:
            builder.document.add("caller facts", f"## The project of the caller\n\n{facts_text(caller_facts)}")
    additions = route_additions(target, builder.sources) if caller_additions is None else caller_additions
    builder.skill(target, brief, additions=additions, include_rules=True, assignment=instructions, work=work)
    return builder.document.finish()
