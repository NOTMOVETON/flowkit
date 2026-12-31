"""Run operations: check who may, what goes in and what comes out, and keep the state they return."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Mapping

from ..context.inputs import Mode, resolve_brief, system_values
from ..context.maps import require_notes
from ..context.parts import Owner
from ..context.routing import Extensions, Router
from ..errors import KernelError
from ..extensions.approvals import approval_command
from ..extensions.contracts import operation_contract
from ..io.files import project_lock
from ..project.tree import Instance, Project
from ..schema import json_text, validate
from ..sessions.receipts import RECEIPTS, check_request_id, fingerprint, replayed, save_receipt
from ..sessions.store import session_key
from ..state.memory import Memory
from ..state.ops import differences
from ..state.parts import part_of, parts_of
from ..state.service import State
from ..storage.service import Storage
from .handler import run_handler

if TYPE_CHECKING:
    from ..api import Kernel

# FlowKit adds these to the result of an operation, so an operation cannot use them itself.
RESERVED = frozenset({"ok", "replayed", "saved"})
Contents = Mapping[str, dict[str, Any]]


@dataclass(frozen=True)
class Proposal:
    """The checked result of an operation and the parts it wants to replace, not checked yet."""

    result: dict[str, Any]
    state: Contents = field(default_factory=dict)


def authorize(kernel: Kernel, owner: Owner, operation: str) -> dict[str, Any]:
    """Return the declaration of an operation if a person allowed the code of its extension to run."""
    extension = owner.extension
    declaration = extension.operations.get(operation)
    if declaration is None:
        raise KernelError("unknown_operation", f"{owner.address} has no operation {operation!r}.",
                          address=owner.address, operation=operation, known=sorted(extension.operations))
    if not kernel.approvals.code_approved(extension):
        command = approval_command(extension)
        raise KernelError("code_not_approved", f"The code of {extension.ref} is not approved on this machine. A person "
                          f"must review it and run: {command}", extension=extension.ref, command=command)
    return declaration


def propose(kernel: Kernel, project: Project, owner: Owner, operation: str, inputs: Mapping[str, Any], *,
            state: Contents, caller: Instance | None = None, mode: Mode = "agent") -> Proposal:
    """Run an operation on ``state`` and return its answer without writing anything.

    ``owner`` is an instance or, for a single call, just an extension. The caller holds the project
    lock, so that nobody changes the state in the meantime.
    """
    extension, instance = owner.extension, owner.instance
    declaration = authorize(kernel, owner, operation)
    contract = operation_contract(extension, operation, "inputs", project.core)
    brief = resolve_brief(contract, inputs, system=system_values(project.root, instance, caller, mode),
                          settings=instance.config.settings if instance else {}, label=f"{operation} inputs")
    require_notes(project, contract, brief.of("caller"), caller or instance)
    system = {"instance": instance.address if instance else None, "folder": str(instance.folder) if instance else None,
              "root": str(project.root)}
    answer = run_handler(extension.root / declaration["handler"], extension.root,
                         {"inputs": brief.values, "state": dict(state), "system": system}, declaration["timeout"])
    result = answer["result"]
    if RESERVED & result.keys():
        raise KernelError("invalid_proposal", f"The result of {operation} uses names of FlowKit: "
                          f"{', '.join(sorted(RESERVED & result.keys()))}.", operation=operation)
    validate(operation_contract(extension, operation, "outputs", project.core).caller_schema, result,
             label=f"{operation} result")
    return Proposal(result, answer.get("state", {}))


def run_in_instance(kernel: Kernel, state: State, instance: Instance, operation: str, inputs: Mapping[str, Any], *,
                    caller: Instance | None = None, mode: Mode = "agent") -> tuple[dict[str, Any], Contents]:
    """Run an operation of an instance on its state. Return the result and the checked parts that change."""
    before = {name: state.read(part) for name, part in parts_of(instance).items()}
    proposal = propose(kernel, state.storage.project, Owner(instance.extension, instance), operation, inputs,
                       state=before, caller=caller, mode=mode)
    checked = {name: state.checked(part_of(instance, name), content) for name, content in proposal.state.items()}
    # The order of works is a queue, so it counts as a difference.
    return proposal.result, {name: content for name, content in checked.items()
                             if json_text(content) != json_text(before[name])}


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


def save_parts(state: State, instance: Instance, contents: Contents) -> None:
    """Write checked parts of an instance."""
    for name, content in contents.items():
        state.write(part_of(instance, name), content)


def call_operation(kernel: Kernel, session: str | None, address: str, operation: str, inputs: Mapping[str, Any],
                   request_id: str, *, caller: str | None = None) -> dict[str, Any]:
    """Run an operation for a session, once for each ``request_id``.

    ``address`` is an instance or ``ext:<extension>``; the latter has no state. ``caller`` is the
    instance the call comes from. The answer is the result of the operation with ``saved``, the
    names of the state parts that changed, if there are any. What it changed counts as seen by the
    session, but nothing else in these parts does.
    """
    namespace = f"operations:{session_key(session)}"
    check_request_id(request_id)
    with project_lock(kernel.root):
        state = State(Storage(kernel.project()))
        project = state.storage.project
        origin = project.instance(caller) if caller else None
        owner = _owner(kernel, project, address, operation, origin)
        authorize(kernel, owner, operation)
        effect = fingerprint({"address": address, "from": caller, "operation": operation, "inputs": dict(inputs),
                              "extension": owner.extension.ref, "digest": owner.extension.digest})
        with kernel.database.transaction(RECEIPTS, write=False) as db:
            prior = replayed(db, namespace, request_id, effect)
        if prior is not None:
            return prior
        if owner.instance is None:
            proposal = propose(kernel, project, owner, operation, inputs, state={}, caller=origin, mode="human")
            if proposal.state:
                raise KernelError("invalid_proposal", "A single call without an instance has no state to change.",
                                  address=address, operation=operation)
            result, contents = proposal.result, {}
        else:
            result, contents = run_in_instance(kernel, state, owner.instance, operation, inputs, caller=origin,
                                               mode="human")
        before: Contents = {name: state.read(part_of(owner.instance, name)) for name in contents}
        reply = {**result, **({"saved": sorted(contents)} if contents else {})}
        # The receipt is committed last: a request that could not be saved may be repeated.
        with kernel.database.transaction(RECEIPTS) as db:
            save_receipt(db, namespace, request_id, effect, reply)
            if owner.instance is not None:
                save_parts(state, owner.instance, contents)
        memory = Memory(kernel.database, session)
        for name, content in contents.items():
            memory.show(part_of(owner.instance, name), differences(before[name], content))
    return reply
