"""Switch a project to another version of an extension after moving the state of its instances."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterable

from ..context.parts import Owner
from ..errors import KernelError
from ..extensions.assemblies import section_leaves
from ..extensions.model import Extension
from ..fields import version, version_key
from ..io.files import read_bytes, write_bytes, write_text
from ..io.paths import PROJECT_FILE
from ..project.config import ExtensionPin, parse_config, pin_version, read_config_text
from ..project.connect import portable_source
from ..project.tree import Instance, Project, load_project
from ..schema import json_text
from ..state.kinds import KINDS, read_part, write_part
from ..state.parts import Part, parts_of
from ..storage.content import anchored, remove_file
from .call import propose

if TYPE_CHECKING:
    from ..api import Kernel


@dataclass(frozen=True)
class _Move:
    """An instance as it will be: the parts to write and what its migration answered."""

    instance: Instance
    parts: tuple[tuple[Part, dict[str, Any]], ...]
    result: dict[str, Any] | None


def upgrade(kernel: Kernel, identifier: str, to: str | None = None) -> dict[str, Any]:
    """Switch every instance of an extension to the version ``to``, by default the newest installed one.

    The caller holds the project lock. The new version may declare an operation ``migrate``. All
    migrations run and all state is checked before anything is written, so a failure changes nothing.
    """
    text = read_config_text(kernel.root)
    config = parse_config(text)
    pin = config.extensions.get(identifier)
    if pin is None:
        raise KernelError("extension_not_declared", f"flowkit.yaml does not declare {identifier}.",
                          extension=identifier)
    if pin.version is None:
        raise KernelError("invalid_request", f"The project uses {identifier} from the folder {pin.path}, which has no "
                          "fixed version.", extension=identifier, path=pin.path)
    target = kernel.store.load(f"{identifier}@{version(to, 'to')}" if to else kernel.store.latest(identifier))
    answer = {"extension": identifier, "from": pin.version, "to": target.version}
    if target.version == pin.version or (to is None and version_key(target.version) < version_key(pin.version)):
        return {**answer, "to": pin.version, "status": "unchanged"}
    source = portable_source(kernel.store.index()[target.ref].source, kernel.root)
    updated = pin_version(text, ExtensionPin(identifier, target.version, source))
    before = load_project(kernel.root, kernel.store, kernel.approvals, config=config)
    after = load_project(kernel.root, kernel.store, kernel.approvals, config=parse_config(updated))
    moves = _plan(kernel, before, after, identifier, pin.version, target)
    _write(kernel.root, [part for move in moves for part in move.parts], updated)
    return {**answer, "status": "upgraded",
            "instances": [{"instance": move.instance.address, "migrated": move.result is not None,
                           **({"result": move.result} if move.result else {})} for move in moves],
            **_differences(before, after, [move.instance.address for move in moves]),
            "code_approved": kernel.approvals.code_approved(target)}


def _plan(kernel: Kernel, before: Project, after: Project, identifier: str, old: str,
          target: Extension) -> list[_Move]:
    """Run every migration; report all instances that cannot move at once."""
    moves, failed = [], []
    for address, broken in after.broken.items():
        if broken.extension_id == identifier:
            failed.append({"instance": address, "problem": broken.error.as_dict()})
    for address, instance in after.instances.items():
        if instance.extension.id != identifier:
            continue
        try:
            # Without the old version, which may be gone, the new one has to read the state itself.
            moves.append(_migrate(kernel, after, before.instances.get(address, instance), instance, old))
        except KernelError as exc:
            failed.append({"instance": address, "problem": exc.as_dict()})
    if failed:
        first = failed[0]
        raise KernelError("upgrade_failed", f"Nothing was changed. {first['instance']} cannot move to {target.ref}: "
                          f"{first['problem']['message']}", extension=identifier, to=target.version, instances=failed)
    return moves


def _migrate(kernel: Kernel, project: Project, old: Instance, new: Instance, old_version: str) -> _Move:
    """Let the new version turn the state as the old one declared it into its own.

    Parts that are switched off move too, because an instance may switch them on again.
    """
    stored = {name: read_part(kernel.root, part) for name, part in parts_of(old, disabled=True).items()}
    parts = parts_of(new, disabled=True)
    result, returned = None, {}
    operation = new.extension.manifest.get("migrate")
    if operation:
        proposal = propose(kernel, project, Owner(new.extension, new), operation,
                           {"from": old_version, "to": new.extension.version}, state=stored)
        result, returned = proposal.result, proposal.state
    unknown = sorted(returned.keys() - parts.keys())
    if unknown:
        raise KernelError("unknown_part", f"{operation} returned parts that {new.extension.ref} does not declare: "
                          f"{', '.join(unknown)}.", parts=unknown, known=sorted(parts))
    changed = []
    for name, part in parts.items():
        current = read_part(kernel.root, part) if name not in stored else stored[name]
        content = returned.get(name, current)
        if content or name in returned:
            content = KINDS[part.kind].validate(part, content)
        moved = name in stored and part.file != parts_of(old, disabled=True)[name].file
        if json_text(content) != json_text(current) or (moved and content):
            changed.append((part, content))
    return _Move(new, tuple(changed), result)


def _write(root: Path, parts: Iterable[tuple[Part, dict[str, Any]]], config: str) -> None:
    """Write the state and then the switch itself. After a failure put back what was written."""
    originals: list[tuple[Path, bytes | None]] = []
    try:
        for part, content in parts:
            originals.append((part.file, _bytes(root, part.file)))
            write_part(root, part, content)
        write_text(root, PROJECT_FILE, config)
    except BaseException:
        for file, data in originals:
            if data is None:
                remove_file(*anchored(root, file))
            else:
                write_bytes(*anchored(root, file), data)
        raise


def _bytes(root: Path, file: Path) -> bytes | None:
    return read_bytes(*anchored(root, file)) if os.path.lexists(file) else None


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
