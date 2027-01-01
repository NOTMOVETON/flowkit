"""Switch a project to another version of an extension after moving the state of its instances."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Iterable

from ..context.parts import Owner
from ..errors import KernelError
from ..extensions.approvals import approval_command
from ..extensions.assemblies import section_leaves
from ..extensions.model import Extension
from ..extensions.store import Installed
from ..fields import version_key
from ..io.content import replace_texts
from ..io.paths import PROJECT_FILE
from ..project.config import ExtensionPin, parse_config, pin_version, read_config_text
from ..project.connect import recorded_pin
from ..project.instance import read_instance, read_instance_text
from ..project.tree import BrokenInstance, Instance, Project, load_pinned, load_project
from ..project.user_rules import UserRules, UserRulesFile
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


def current_pin(kernel: Kernel, identifier: str) -> ExtensionPin:
    """Require a project declaration with a fixed version before looking for a new one."""
    pin = parse_config(read_config_text(kernel.root)).extensions.get(identifier)
    if pin is None:
        raise KernelError("extension_not_declared", f"flowkit.yaml does not declare {identifier}.",
                          extension=identifier)
    if pin.version is None:
        raise KernelError("invalid_request", f"The project uses {identifier} from the folder {pin.path}, which has no "
                          "fixed version.", extension=identifier, path=pin.path)
    return pin


def upgrade_target(kernel: Kernel, pin: ExtensionPin, to: str | None) -> Extension:
    """Choose an installed version, never going backwards without an explicit request."""
    ref = f"{pin.id}@{to}" if to else kernel.store.latest(pin.id)
    if to is None and version_key(ref.partition("@")[2]) < version_key(pin.version):
        ref = pin.ref
    return kernel.store.load(ref)


def upgrade(kernel: Kernel, pin: ExtensionPin, target: Extension, *, preview: Installed | None = None) -> dict[str, Any]:
    """Plan a switch with a proposed index record, or apply it under the project lock.

    A preview can use a staged version and never runs a handler. For a real switch recheck both
    versions after the person agreed, before running any migration.
    """
    text = read_config_text(kernel.root)
    config = parse_config(text)
    identifier = pin.id
    if config.extensions.get(identifier) != pin:
        raise KernelError("extension_mismatch", "The project changed. Check its version and repeat the upgrade.")
    answer = {"extension": identifier, "from": pin.version, "to": target.version}
    if target.version == pin.version:
        return {**answer, "status": "unchanged"}
    if preview is None:
        selected = kernel.store.load(target.ref)
        if selected.digest != target.digest:
            raise KernelError("extension_integrity", f"{target.ref} changed. Review it and repeat the upgrade.")
        target = selected
    record = preview or kernel.store.index()[target.ref]
    updated = pin_version(text, recorded_pin(record, kernel.root))
    user = UserRulesFile(kernel.user.config, identifier).load(target, kernel.core)
    before = load_project(kernel.root, kernel.store, kernel.approvals, config=config)
    after = load_project(kernel.root, kernel.store, kernel.approvals, config=parse_config(updated), candidate=target)
    state = kernel.open_state(kernel.open_storage(after))
    moves = _plan(kernel, state, before, identifier, pin.version, target, preview is not None)
    addresses = [move.instance.address for move in moves]
    old = _previous_extension(kernel, before, pin)
    differences = _differences(after, addresses, user, old, target)
    if preview is not None:
        return {**answer, "status": "planned", "instances": addresses, "migrate": target.manifest.get("migrate"),
                "code_approved": kernel.approvals.code_approved(target), "digest": target.digest, **differences}
    # Publish the version pin last so the old version stays selected until all state files are in place.
    # The batch restores failed writes while the process runs. It cannot recover an interrupted process.
    replace_texts(kernel.root, {**{part.file: state.text(part, content) for move in moves for part, content in move.parts},
                                kernel.root / PROJECT_FILE: updated})
    approved = kernel.approvals.code_approved(target)
    return {**answer, "status": "upgraded",
            "instances": [{"instance": move.instance.address, "migrated": move.result is not None,
                           **({"result": move.result} if move.result else {})} for move in moves],
            **differences,
            # The new version may keep its state in other files.
            **state.refresh_git(), "code_approved": approved,
            **({} if approved else {"approve": approval_command(target)})}


def _plan(kernel: Kernel, state: StateService, before: Project, identifier: str, old: str,
          target: Extension, preview: bool) -> list[_Move]:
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
            moves.append(_migrate(kernel, state, before.instances.get(address, instance), instance, old, preview))
        except KernelError as exc:
            failed.append({"instance": address, "problem": exc.as_dict()})
    if failed:
        first = failed[0]
        raise KernelError("upgrade_failed", f"The project was not changed. {first['instance']} cannot move to {target.ref}: "
                          f"{first['problem']['message']}", extension=identifier, to=target.version, instances=failed)
    return moves


def _written_extension(kernel: Kernel, broken: BrokenInstance) -> str | None:
    """Return the extension that a malformed ``instance.yaml`` names all the same, if that much can be read."""
    try:
        config, _ = read_instance(read_instance_text(kernel.root, broken.path))
    except KernelError:
        return None
    return config.extension if config else None


def _migrate(kernel: Kernel, state: StateService, old: Instance, new: Instance, old_version: str,
             preview: bool) -> _Move:
    """Let the new version turn the state as the old one declared it into its own.

    Parts that are switched off move too, because an instance may switch them on again.
    """
    old_parts = parts_of(old, disabled=True)
    stored = {name: state.read(part) for name, part in old_parts.items()}
    parts = parts_of(new, disabled=True)
    result, returned = None, {}
    operation = new.extension.manifest.get("migrate")
    if operation and preview:
        return _Move(new, (), None)  # Only the handler can tell us what the new state would be.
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


def _previous_extension(kernel: Kernel, before: Project, pin: ExtensionPin) -> Extension | None:
    """Find the old files for comparison, including for extensions used without an instance."""
    for instance in before.instances.values():
        if instance.extension.id == pin.id:
            return instance.extension
    try:
        return load_pinned(pin, kernel.root, kernel.store, kernel.approvals)
    except KernelError:
        return None  # The switch still works when the old files are missing or unreadable.


def _differences(after: Project, addresses: Iterable[str], user: UserRules, old: Extension | None,
                 target: Extension) -> dict[str, Any]:
    """Name what a person should compare: replaced assemblies that changed, and another initial layout."""
    if old is None:
        return {"replacements_to_review": []}
    review = []
    layers = [({"instance": address}, after.instances[address].config.skills) for address in addresses]
    layers.append(({"source": str(user.path)}, user.skills))
    for origin, skills in layers:
        for skill, rules in skills.items():
            if rules.replace:
                texts = [_assemblies(after.core, extension, skill) for extension in (old, target)]
                review += [{**origin, "skill": skill, "assembly": name} for name in rules.replace
                           if texts[0].get(name) != texts[1].get(name)]
    old_layout, new_layout = old.manifest["layout"], target.manifest["layout"]
    layout = {path: new_layout.get(path) for path in sorted({*old_layout, *new_layout})
              if old_layout.get(path) != new_layout.get(path)}
    return {"replacements_to_review": review, **({"layout_changes": layout} if layout else {})}


def _assemblies(core: Extension, extension: Extension, skill: str) -> dict[str, list[str]]:
    """Return the texts behind every assembly that the instructions of a skill use."""
    if skill not in extension.manifest["skills"]:
        return {}  # A user may already have written rules for a skill in the new version only.
    found: dict[str, dict[str, None]] = {}
    for leaf in section_leaves(extension, extension.manifest["skills"][skill]["instructions"], core, skill):
        for name in leaf.uses:
            found.setdefault(name, {})[leaf.content] = None
    return {name: list(texts) for name, texts in found.items()}
