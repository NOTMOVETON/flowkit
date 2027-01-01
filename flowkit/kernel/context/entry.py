"""The project entry and the instance entry, as far as the context area knows them."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Iterator

from ..errors import KernelError
from ..extensions.model import CORE_ID
from ..extensions.templates import NO_BRIEF
from ..project.tree import Instance
from ..storage.api import StorageService
from .document import TextOrigin, one_line
from .maps import description_of, folders
from .parts import Owner, expand
from .providers import Providers, Scope, Section, slot_name
from .routing import skill_rules
from .sources import facts_text

if TYPE_CHECKING:
    from ..api import Kernel

ORDER = 100
_NAME = "context"
# A reason names the commands that help, so it is not cut like a description.
_REASON_LENGTH = 800


def default_providers() -> Providers:
    """A registry with the sections of this area. Other areas add theirs when a kernel is built."""
    providers = Providers()
    providers.register(_NAME, entry_sections, order=ORDER)
    return providers


@dataclass(frozen=True)
class EntryText:
    """A text that an entry holds, with the slot and the section it has there."""

    slot: str
    section: str
    origin: TextOrigin | None = None


def entry_texts(scope: Scope) -> dict[str, EntryText]:
    """Return the texts of the entry of a project or an instance by what they say without their headings.

    An executor of an assignment gets some of them in another place. With this they are remembered like the
    entry itself, so neither is repeated after the other.
    """
    owner = Owner(scope.instance.extension, scope.instance) if scope.instance else Owner(scope.project.core)
    if scope.instance is None:
        sections, plain = _project(scope), {"description": scope.project.config.description or "",
                                            "instructions": scope.sources.project_instructions()}
    else:
        sections, plain = _instance_texts(scope, owner, include_rules=True), {}
        if scope.instance.config.rules is not None:
            plain["rules"] = scope.sources.local_text(scope.instance, scope.instance.config.rules, "rules")
        plain["repository"] = scope.sources.repository_rules(scope.instance)
    found: dict[str, EntryText] = {}
    for section in sections:
        text = plain.get(section.slot, section.text).strip("\n")
        if text:
            origin = section.origin or TextOrigin(owner.extension.ref, owner.instance.address if owner.instance else None)
            found.setdefault(text, EntryText(section.delivery_slot or slot_name(scope, _NAME, section.slot),
                                             section.text, origin))
    return found


def entry_sections(kernel: Kernel, session: str, scope: Scope) -> Iterator[Section]:
    """Provide the entry texts of a project or an instance; a skill is rendered elsewhere."""
    if scope.kind == "project":
        sections, origin = _project(scope), TextOrigin(scope.project.core.ref)
    elif scope.kind == "instance" and scope.instance is not None:
        instance = scope.instance
        sections, origin = _instance(scope, instance), TextOrigin(instance.extension.ref, instance.address)
    else:
        return
    for section in sections:
        yield replace(section, origin=section.origin or origin)


def _assembly(scope: Scope, owner: Owner, slot: str) -> Iterator[Section]:
    if "entry" not in owner.extension.manifest:
        return
    parts = expand(owner, [owner.extension.manifest["entry"]], scope.sources, where=f"{owner.address} entry")
    for index, part in enumerate(parts):
        # Separate slots: a changed state part does not repeat the texts around it.
        yield Section(f"{slot}:{index}", scope.texts.text(part, owner.instance, {}, NO_BRIEF), origin=part.origin)


def _project(scope: Scope) -> Iterator[Section]:
    project = scope.project
    yield from _assembly(scope, Owner(project.core), "core")
    yield Section("description", f"# Project\n\nRoot: `{project.root}`\n\n{project.config.description or ''}")
    instructions = project_instructions(scope)
    if instructions:
        yield instructions
    if scope.requested:
        yield Section("instances", _instances(scope.storage))


def project_instructions(scope: Scope) -> Section | None:
    """The project's instructions, also needed by delegated calls from an instance."""
    instructions = scope.sources.project_instructions()
    return Section("instructions", f"## Project instructions\n\n{instructions}") if instructions else None


def _instances(storage: StorageService) -> str:
    project, lines = storage.project, ["## Instances", ""]
    for item in project.instances.values():
        working = " (working folder)" if item.extension.origin == "working" else ""
        lines.append(f"- `{item.address}` — {item.extension.ref}{working} — {one_line(description_of(storage, item))}")
    for broken in project.broken.values():
        lines.append(f"- `{broken.address}` — {broken.extension_id or 'unknown extension'} — disabled: "
                     f"{one_line(broken.error.message, _REASON_LENGTH)}")
    return "\n".join(lines) if len(lines) > 2 else "## Instances\n\nNone yet. `connect` creates one."


def _instance(scope: Scope, instance: Instance) -> Iterator[Section]:
    owner = Owner(instance.extension, instance, scope.extensions.user_rules(instance.extension))
    yield Section("description", _description(scope.storage, instance))
    yield from _instance_texts(scope, owner, include_rules=scope.requested)
    yield Section("folders", _folders(scope.storage, instance))
    yield Section("skills", _skills(owner))
    yield Section("extensions", _extensions(scope, instance))


def _instance_texts(scope: Scope, owner: Owner, *, include_rules: bool) -> Iterator[Section]:
    """What the extension, the instance and its repository tell every agent that works there."""
    instance = owner.instance
    assert instance is not None
    if instance.extension.id != CORE_ID:
        # The entry of Core already opens every project.
        yield from _assembly(scope, owner, "entry")
    if include_rules:
        if common := user_rule_section(owner):
            yield common
        if rules := instance_rules(scope, instance):
            yield rules
    yield Section("facts", _facts(instance))
    if include_rules and (repository := repository_rules(scope, instance)):
        yield repository


def rule_entry(instance: Instance, section: Section) -> EntryText:
    """Identify a rules section of an instance from any place that gives its text."""
    return EntryText(f"{instance.address}:{_NAME}:{section.slot}", section.text,
                     TextOrigin(instance.extension.ref, instance.address))


def instance_rule_section(instance: Instance, rules: str) -> Section:
    """Build the entry section for the rules of the instance."""
    return Section("rules", f"## Rules of `{instance.address}`\n\n{rules}")


def repository_rule_section(instance: Instance, rules: str) -> Section:
    """Build the entry section for the rules of the repository."""
    return Section("repository", f"## Repository rules\n\nThey have the same priority as the rules of "
                   f"`{instance.address}`.\n\n{rules}")


def instance_rules(scope: Scope, instance: Instance) -> Section | None:
    """The rules for all work of this instance, with their entry heading."""
    source = instance.config.rules
    if source is None:
        return None
    rules = scope.sources.local_text(instance, source, "rules")
    return instance_rule_section(instance, rules)


def repository_rules(scope: Scope, instance: Instance) -> Section | None:
    """The project's repository rules when the agent environment does not supply them."""
    repository = scope.sources.repository_rules(instance)
    return repository_rule_section(instance, repository) if repository else None


def user_rule_title(owner: Owner) -> str:
    """Name the source of rules set by the user for an extension."""
    return f"User rules for `{owner.extension.id}`"


def user_rule_section(owner: Owner) -> Section | None:
    """Render the common rule with a slot shared by all uses of the extension."""
    rules = owner.user_rules
    if rules is None or rules.rules is None:
        return None
    text = rules.text(rules.rules, "rules")
    return Section("user-rules", f"## {user_rule_title(owner)}\n\n{text}",
                   origin=TextOrigin(owner.extension.ref),
                   delivery_slot=f":{_NAME}:user-rules:{owner.extension.id}")


def _description(storage: StorageService, instance: Instance) -> str:
    working = ", working folder" if instance.extension.origin == "working" else ""
    lines = [f"# {instance.address}", "", f"Extension: {instance.extension.ref}{working}",
             f"Folder: `{instance.folder}`"]
    addresses = sorted(storage.project.addresses.values())
    outer = [item for item in addresses if instance.address.startswith(item + ".")]
    inner = [item for item in addresses if item.startswith(instance.address + ".")]
    if outer:
        lines.append(f"Lies inside: {_codes(outer)}. Their rules do not apply here.")
    if inner:
        lines.append(f"Contains: {_codes(inner)}. The rules of this instance do not apply there.")
    return "\n".join([*lines, "", description_of(storage, instance)])


def _codes(names: list[str]) -> str:
    return ", ".join(f"`{name}`" for name in names)


def _facts(instance: Instance) -> str:
    unusable = "\n".join(f"- Not available: {warning.message}" for warning in instance.warnings)
    lines = "\n".join(text for text in (facts_text(instance.facts), unusable) if text)
    return f"## What it works on\n\n{lines}" if lines else ""


def _folders(storage: StorageService, instance: Instance) -> str:
    try:
        described = folders(storage, instance)
    except KernelError as exc:
        return f"## Folders\n\nThe map cannot be read: {exc.message}"
    lines = "\n".join(f"- `{path}` — {one_line(about)}" for path, about in described.items())
    return f"## Folders\n\n{lines}" if lines else ""


def _skills(owner: Owner) -> str:
    lines = [f"- `{owner.address}.{name}` — {one_line(node['description'])}"
             for name, node in owner.extension.manifest["skills"].items() if skill_rules(owner, name).enabled]
    return "## Skills\n\n" + ("\n".join(lines) or "All skills are switched off.")


def _extensions(scope: Scope, instance: Instance) -> str:
    """List what can be called from here without an instance of its own."""
    lines = []
    for identifier in scope.extensions.ids():
        if identifier in (instance.extension.id, CORE_ID) or not scope.project.visible(instance, identifier):
            continue
        try:
            extension = scope.extensions.load(identifier)
            owner = Owner(extension, user_rules=scope.extensions.user_rules(extension))
        except KernelError as exc:
            lines.append(f"- `ext:{identifier}` — not available: {one_line(exc.message)}")
            continue
        lines.append(f"- `ext:{identifier}` — {one_line(extension.description)} — skills: "
                     f"{', '.join(name for name in extension.manifest['skills'] if skill_rules(owner, name).enabled)}")
    if not lines:
        return ""
    return (f"## Other extensions\n\nOpen `ext:<extension>.<skill>` for a single call without an instance, with "
            f"from `{instance.address}` when it is about this one.\n\n" + "\n".join(lines))
