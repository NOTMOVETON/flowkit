"""Run operations: check who may, what goes in and what comes out, and keep the state they return."""

from __future__ import annotations

from contextlib import ExitStack, contextmanager, nullcontext
from dataclasses import dataclass, field
import sqlite3
from typing import TYPE_CHECKING, Any, Callable, Iterator, Mapping

from ..context.inputs import Mode, resolve_brief, system_values
from ..context.maps import require_notes
from ..context.parts import Owner
from ..context.routing import Extensions, Router
from ..errors import KernelError
from ..extensions.contracts import operation_contract
from ..extensions.store import folder_digest
from ..io.content import read_content
from ..io.files import project_lock, task_lock
from ..io.paths import join, relative_path
from ..io.store import session_key
from ..project.tree import Instance, Project
from ..schema import json_text, validate
from ..sessions.receipts import RECEIPTS, check_request_id, fingerprint, replayed, save_receipt
from ..state.api import StateService, part_of, parts_of
from .handler import run_handler

if TYPE_CHECKING:
    from ..api import Kernel

# FlowKit adds these to the result of an operation, so an operation cannot use them itself.
RESERVED = frozenset({"ok", "replayed", "saved"})
Contents = Mapping[str, dict[str, Any]]


@dataclass(frozen=True)
class Proposal:
    """The checked result of an operation, and the parts it wants to replace and the files it says it wrote,
    both not checked yet."""

    result: dict[str, Any]
    state: Contents = field(default_factory=dict)
    files: tuple[str, ...] = ()


@dataclass(frozen=True)
class Outcome:
    """What an operation of an instance gave: its result, the checked parts it wants to change, and the
    files it says it wrote, relative to the instance, with their digests right after it ended."""

    result: dict[str, Any]
    contents: Contents
    files: Mapping[str, str]


def authorize(kernel: Kernel, owner: Owner, operation: str) -> dict[str, Any]:
    """Return the declaration of an operation if a person allowed the code of its extension to run."""
    extension = owner.extension
    declaration = extension.operations.get(operation)
    if declaration is None:
        raise KernelError("unknown_operation", f"{owner.address} has no operation {operation!r}.",
                          address=owner.address, operation=operation, known=sorted(extension.operations))
    kernel.approvals.require_code(extension)
    return declaration


def propose(kernel: Kernel, project: Project, owner: Owner, operation: str, inputs: Mapping[str, Any], *,
            state: Contents, caller: Instance | None = None, mode: Mode = "agent") -> Proposal:
    """Run an operation on ``state`` and return its answer without writing anything.

    ``owner`` is an instance or, for a single call, just an extension. This may take minutes, so call
    it without the project lock and merge what comes back with :func:`save_parts`.
    """
    extension, instance = owner.extension, owner.instance
    declaration = authorize(kernel, owner, operation)
    contract = operation_contract(extension, operation, "inputs", project.core)
    brief = resolve_brief(contract, inputs, system=system_values(project.root, instance, caller, mode),
                          settings=instance.config.settings if instance else {}, label=f"{operation} inputs")
    require_notes(kernel.open_storage(project), contract, brief.of("caller"), caller or instance)
    secrets = kernel.secrets.deliver(extension, instance, operation)
    system = {"instance": instance.address if instance else None, "folder": str(instance.folder) if instance else None,
              "root": str(project.root)}
    request = {"inputs": brief.values, "state": dict(state), "system": system}
    answer = run_handler(extension.root / declaration["handler"], extension.root, request, declaration["timeout"],
                         secrets)
    result = answer["result"]
    if RESERVED & result.keys():
        raise KernelError("invalid_proposal", f"The result of {operation} uses names of FlowKit: "
                          f"{', '.join(sorted(RESERVED & result.keys()))}.", operation=operation)
    validate(operation_contract(extension, operation, "outputs", project.core).caller_schema, result,
             label=f"{operation} result")
    return Proposal(result, answer.get("state", {}), tuple(answer.get("files", ())))


def given_parts(state: StateService, instance: Instance) -> Contents:
    """Read what an operation of an instance is given. The caller holds the project lock."""
    return {name: state.read(part) for name, part in parts_of(instance).items()}


def run_in_instance(kernel: Kernel, state: StateService, instance: Instance, operation: str, inputs: Mapping[str, Any],
                    given: Contents, *, caller: Instance | None = None, mode: Mode = "agent") -> Outcome:
    """Run an operation of an instance on the parts it is given, without the project lock."""
    proposal = propose(kernel, state.storage.project, Owner(instance.extension, instance), operation, inputs,
                       state=given, caller=caller, mode=mode)
    files = {path: found.digest for path in (relative_path(item, "written file") for item in proposal.files)
             if (found := read_content(state.storage.root, join(instance.path, path))) is not None}
    checked = {name: state.checked(part_of(instance, name), content, given[name])
               for name, content in proposal.state.items()}
    # The order of works is a queue, so it counts as a difference.
    contents = {name: content for name, content in checked.items() if json_text(content) != json_text(given[name])}
    return Outcome(proposal.result, contents, files)


def _owner(kernel: Kernel, project: Project, address: str, operation: str, caller: Instance | None) -> Owner:
    """Find what an operation belongs to; its extension must be visible from the caller."""
    router = Router(project, Extensions(project, kernel.store, kernel.approvals))
    if not address.startswith("ext:"):
        project.instance(address)
        return router.locate(address, caller)[0]
    owner, name = router.locate(f"{address}.{operation}", caller)
    if name != operation:
        raise KernelError("invalid_request", f"Name an instance or ext:<extension>, not {address!r}.",
                          address=address)
    return owner


def current_instance(project: Project, known: Instance) -> Instance:
    """Find an instance again after an operation ran; meanwhile it may have been disconnected or replaced."""
    found = project.instances.get(known.address)
    if found is None or (found.path, found.extension.ref, found.extension.digest) != (
            known.path, known.extension.ref, known.extension.digest):
        raise KernelError("state_changed", f"{known.address} was changed while the operation ran. Its state is as it "
                          "was; repeat the call.", instance=known.address)
    return found


@contextmanager
def save_parts(state: StateService, instance: Instance, given: Contents,
               contents: Contents) -> Iterator[dict[str, dict[str, Any]]]:
    """Write what an operation changed together with what others changed while it ran.

    The caller holds the project lock. Yield the parts that were written, by name, with their former
    content. If writing or the block fails, restore their files. When both changed the same field,
    nothing is written.
    """
    merged, before, conflicts = {}, {}, []
    for name, content in contents.items():
        part = part_of(instance, name)
        current = before[name] = state.read(part)
        if json_text(current) == json_text(given[name]):
            merged[name] = content
            continue
        merged[name], found = state.merged(part, given[name], current, content)
        conflicts += [{"part": name, **conflict.as_dict()} for conflict in found]
    if conflicts:
        fields = ", ".join(f"{item['part']}.{item['field']}" for item in conflicts)
        raise KernelError("state_changed", f"Others changed {fields} while the operation ran. The state is as they "
                          "left it; repeat the call.", instance=instance.address, conflicts=conflicts)
    checked = {name: content if content is contents[name] else state.checked(
        part_of(instance, name), content, before[name])
               for name, content in merged.items()}
    changed = {name: content for name, content in checked.items() if json_text(content) != json_text(before[name])}
    parts = [(part_of(instance, name), content) for name, content in changed.items()]
    with state.write_parts(parts) if parts else nullcontext():
        yield {name: before[name] for name in changed}


def call_operation(kernel: Kernel, session: str | None, address: str, operation: str, inputs: Mapping[str, Any],
                   request_id: str, *, caller: str | None = None) -> dict[str, Any]:
    """Run an operation for a session, once for each ``request_id``.

    ``address`` is an instance or ``ext:<extension>``; the latter has no state. ``caller`` is the
    instance the call comes from. The answer is the result of the operation with ``saved``, the
    names of the state parts that changed, if there are any. What it changed counts as seen by the
    session, but nothing else in these parts does. Other sessions go on working while it runs.
    """
    namespace = f"operations:{session_key(session)}"
    check_request_id(request_id)
    with task_lock(kernel.root, namespace, request_id):
        with project_lock(kernel.root):
            state = kernel.open_state(kernel.open_storage())
            project = state.storage.project
            origin = project.instance(caller) if caller else None
            owner = _owner(kernel, project, address, operation, origin)
            authorize(kernel, owner, operation)
            given = given_parts(state, owner.instance) if owner.instance else {}
        mode: Mode = "human" if kernel.human else "agent"
        extension = owner.extension
        digest = folder_digest(extension.root) if extension.origin == "working" else extension.digest
        # Older receipts always meant "human". Only a contract asking for the mode can observe the difference.
        identity = {"address": address, "from": caller, "operation": operation, "inputs": dict(inputs),
                    "extension": extension.ref, "digest": digest}
        if mode == "agent" and "call.mode" in operation_contract(
                extension, operation, "inputs", project.core).system.values():
            identity["mode"] = mode
        effect = fingerprint(identity)
        with kernel.database.transaction(RECEIPTS, write=False) as db:
            prior = replayed(db, namespace, request_id, effect)
        if prior is not None:
            return prior
        if owner.instance is not None:
            outcome = run_in_instance(kernel, state, owner.instance, operation, inputs, given, caller=origin,
                                      mode=mode)
            return _finish(kernel, session, owner.instance, given, outcome,
                           lambda db, reply: save_receipt(db, namespace, request_id, effect, reply))
        proposal = propose(kernel, project, owner, operation, inputs, state={}, caller=origin, mode=mode)
        if proposal.state:
            raise KernelError("invalid_proposal", "A single call without an instance has no state to change.",
                              address=address, operation=operation)
        with kernel.database.transaction(RECEIPTS) as db:
            save_receipt(db, namespace, request_id, effect, proposal.result)
        return proposal.result


def _finish(kernel: Kernel, session: str | None, known: Instance, given: Contents, outcome: Outcome,
            receipt: Callable[[sqlite3.Connection, dict[str, Any]], None]) -> dict[str, Any]:
    """Save what an operation changed, then its receipt. A request that could not be saved may be repeated."""
    with project_lock(kernel.root):
        state = kernel.open_state(kernel.open_storage())
        instance = current_instance(state.storage.project, known)
        with kernel.changing_state(state, instance), ExitStack() as written:
            with kernel.database.transaction(RECEIPTS) as db:
                # Wait for the database before publishing files, and keep their rollback until commit succeeds.
                before = written.enter_context(save_parts(state, instance, given, outcome.contents))
                reply = {**outcome.result, **({"saved": sorted(before)} if before else {})}
                receipt(db, reply)
        after = {name: state.read(part_of(instance, name)) for name in before}
    memory = state.memory(session)
    for name, content in after.items():
        memory.show_changes(part_of(instance, name), before[name], content)
    return reply
