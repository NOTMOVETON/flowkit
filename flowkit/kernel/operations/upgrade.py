"""Switch a project to another version of an extension after moving the state of its instances."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Iterable

from ..context.parts import Owner
from ..errors import KernelError
from ..extensions.approvals import approval_command
from ..extensions.assemblies import section_leaves
from ..extensions.model import Extension
from ..fields import version, version_key
from ..io.content import replace_texts
from ..io.paths import PROJECT_FILE
from ..project.config import ExtensionPin, parse_config, pin_version, read_config_text
from ..project.connect import recorded_pin
from ..project.instance import read_instance, read_instance_text
from ..project.tree import BrokenInstance, Instance, Project, load_project
from ..schema import json_text
from ..state.api import Part, StateService, parts_of
from .call import propose

if TYPE_CHECKING:
    from ..api import Kernel


@dataclass(frozen=True)
class _Move:
    """An instance as it will be: the parts to write and what its migration answered."""

    instance: Instance
    parts: tuple[tuple[Part, dict[str, Any]], ...]
    result: dict[str, Any] | None


def upgrade_target(kernel: Kernel, identifier: str, to: str | None = None) -> tuple[ExtensionPin, Extension]:
    """Return what a project uses now and what it would switch to: ``to`` or the newest installed version.

    Without ``to`` an older version is never chosen.
    """
    pin = parse_config(read_config_text(kernel.root)).extensions.get(identifier)
    if pin is None:
        raise KernelError("extension_not_declared", f"flowkit.yaml does not declare {identifier}.",
                          extension=identifier)
    if pin.version is None:
        raise KernelError("invalid_request", f"The project uses {identifier} from the folder {pin.path}, which has no "
                          "fixed version.", extension=identifier, path=pin.path)
    ref = f"{identifier}@{version(to, 'to')}" if to else kernel.store.latest(identifier)
    if to is None and version_key(ref.partition("@")[2]) < version_key(pin.version):
        ref = pin.ref
    return pin, kernel.store.load(ref)


def upgrade(kernel: Kernel, identifier: str, to: str) -> dict[str, Any]:
    """Switch every instance of an extension to the version ``to``.

    The caller holds the project lock. The new version may declare an operation ``migrate``. All
    migrations run and all state is checked before anything is written, so a failure changes nothing.
    """
    text = read_config_text(kernel.root)
    config = parse_config(text)
    pin, target = upgrade_target(kernel, identifier, to)
    answer = {"extension": identifier, "from": pin.version, "to": target.version}
    if target.version == pin.version:
        return {**answer, "status": "unchanged"}
    updated = pin_version(text, recorded_pin(kernel.store.index()[target.ref], kernel.root))
    before = load_project(kernel.root, kernel.store, kernel.approvals, config=config)
    after = load_project(kernel.root, kernel.store, kernel.approvals, config=parse_config(updated))
    state = kernel.open_state(kernel.open_storage(after))
    moves = _plan(kernel, state, before, identifier, pin.version, target)
    # Publish the version pin last so the old version stays selected until all state files are in place.
    # The batch restores failed writes while the process runs. It cannot recover an interrupted process.
    replace_texts(kernel.root, {**{part.file: state.text(part, content) for move in moves for part, content in move.parts},
                                kernel.root / PROJECT_FILE: updated})
    approved = kernel.approvals.code_approved(target)
    return {**answer, "status": "upgraded",
            "instances": [{"instance": move.instance.address, "migrated": move.result is not None,
                           **({"result": move.result} if move.result else {})} for move in moves],
            **_differences(before, after, [move.instance.address for move in moves]),
            # The new version may keep its state in other files.
            **state.refresh_git(), "code_approved": approved,
            **({} if approved else {"approve": approval_command(target)})}


def _plan(kernel: Kernel, state: StateService, before: Project, identifier: str, old: str,
          target: Extension) -> list[_Move]:
    """Run every migration; report all instances that cannot move at once. ``state`` is that of the new project."""
    after = state.storage.project
    moves, failed = [], []
    for address, broken in after.broken.items():
        own = broken.extension_id or _written_extension(kernel, broken)
        if own is None:
            unsure = KernelError(broken.error.code, f"FlowKit cannot tell whether it belongs to {identifier}, so "
                                 f"repair it or disconnect it first. {broken.error.message}", **broken.error.details)
            failed.append({"instance": address, "problem": unsure.as_dict()})
        elif own == identifier:
            failed.append({"instance": address, "problem": broken.error.as_dict()})
    for address, instance in after.instances.items():
        if instance.extension.id != identifier:
            continue
        try:
            # Without the old version, which may be gone, the new one has to read the state itself.
            moves.append(_migrate(kernel, state, before.instances.get(address, instance), instance, old))
        except KernelError as exc:
            failed.append({"instance": address, "problem": exc.as_dict()})
    if failed:
        first = failed[0]
        raise KernelError("upgrade_failed", f"Nothing was changed. {first['instance']} cannot move to {target.ref}: "
                          f"{first['problem']['message']}", extension=identifier, to=target.version, instances=failed)
    return moves


def _written_extension(kernel: Kernel, broken: BrokenInstance) -> str | None:
    """Return the extension that a malformed ``instance.yaml`` names all the same, if that much can be read."""
    try:
        config, _ = read_instance(read_instance_text(kernel.root, broken.path))
    except KernelError:
        return None
    return config.extension if config else None


def _migrate(kernel: Kernel, state: StateService, old: Instance, new: Instance, old_version: str) -> _Move:
    """Let the new version turn the state as the old one declared it into its own.

    Parts that are switched off move too, because an instance may switch them on again.
    """
    old_parts = parts_of(old, disabled=True)
    stored = {name: state.read(part) for name, part in old_parts.items()}
    parts = parts_of(new, disabled=True)
    result, returned = None, {}
    operation = new.extension.manifest.get("migrate")
    if operation:
        proposal = propose(kernel, state.storage.project, Owner(new.extension, new), operation,
                           {"from": old_version, "to": new.extension.version}, state=stored)
        result, returned = proposal.result, proposal.state
    unknown = sorted(returned.keys() - parts.keys())
    if unknown:
        raise KernelError("unknown_part", f"{operation} returned parts that {new.extension.ref} does not declare: "
                          f"{', '.join(unknown)}.", parts=unknown, known=sorted(parts))
    changed = []
    for name, part in parts.items():
        current = state.read(part) if name not in stored else stored[name]
        content = returned.get(name, current)
        if content or name in returned:
            previous = current if name not in old_parts or old_parts[name].kind == part.kind else {}
            content = state.checked(part, content, previous, check_names=False)
        moved = name in old_parts and part.file != old_parts[name].file
        if json_text(content) != json_text(current) or (moved and content):
            changed.append((part, content))
    return _Move(new, tuple(changed), result)


def _differences(before: Project, after: Project, addresses: Iterable[str]) -> dict[str, Any]:
    """Name what a person should compare: replaced assemblies that changed, and another initial layout."""
    pairs = [(before.instances[address], after.instances[address]) for address in addresses
             if address in before.instances]
    review = []
    for old, new in pairs:
        for skill, rules in new.config.skills.items():
            if rules.replace:
                texts = [_assemblies(after.core, item.extension, skill) for item in (old, new)]
                review += [{"instance": new.address, "skill": skill, "assembly": name} for name in rules.replace
                           if texts[0].get(name) != texts[1].get(name)]
    layout = {}
    if pairs:
        folders = [item.extension.manifest["layout"] for item in pairs[0]]
        layout = {path: folders[1].get(path) for path in sorted({*folders[0], *folders[1]})
                  if folders[0].get(path) != folders[1].get(path)}
    return {"replacements_to_review": review, **({"layout_changes": layout} if layout else {})}


def _assemblies(core: Extension, extension: Extension, skill: str) -> dict[str, list[str]]:
    """Return the texts behind every assembly that the instructions of a skill use."""
    found: dict[str, dict[str, None]] = {}
    for leaf in section_leaves(extension, extension.manifest["skills"][skill]["instructions"], core, skill):
        for name in leaf.uses:
            found.setdefault(name, {})[leaf.content] = None
    return {name: list(texts) for name, texts in found.items()}
