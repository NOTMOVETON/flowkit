"""Compare the files of an instance with its map."""

from __future__ import annotations

from dataclasses import dataclass

from ..io.paths import join
from ..project.tree import Instance, Project
from .content import read_content
from .map import InstanceMap
from .scan import scan
from .shadow import Shadows


@dataclass(frozen=True)
class Move:
    """A registered file found under another path with the same content."""

    id: str
    old: str
    new: str


@dataclass(frozen=True)
class Check:
    """Paths of an instance by status."""

    unchanged: tuple[str, ...]
    changed: tuple[str, ...]
    missing: tuple[str, ...]
    moved: tuple[Move, ...]
    new: tuple[str, ...]


def compare(project: Project, instance: Instance, content: InstanceMap, shadows: Shadows) -> Check:
    """Find out the status of every registered and unregistered file without changing the map."""
    unchanged, changed, missing = [], [], []
    for path, entry in sorted(content.files.items()):
        found = read_content(project.root, join(instance.path, path))
        if found is None:
            missing.append(path)
        elif found.digest == entry.digest:
            unchanged.append(path)
            shadows.refresh(instance.address, entry, found)
        else:
            changed.append(path)
    new = [path for path in scan(project, instance, content.ignore) if path not in content.files]
    moved = _moves(project, instance, content, missing, new)
    old_paths, new_paths = {move.old for move in moved}, {move.new for move in moved}
    return Check(tuple(unchanged), tuple(changed), tuple(path for path in missing if path not in old_paths),
                 tuple(moved), tuple(path for path in new if path not in new_paths))


def _moves(project: Project, instance: Instance, content: InstanceMap, missing: list[str],
           new: list[str]) -> list[Move]:
    """Pair missing and new files that alone share a digest."""
    lost: dict[str, list[str]] = {}
    for path in missing:
        lost.setdefault(content.files[path].digest, []).append(path)
    if not lost:
        return []
    appeared: dict[str, list[str]] = {}
    for path in new:
        found = read_content(project.root, join(instance.path, path))
        if found is not None:
            appeared.setdefault(found.digest, []).append(path)
    return [Move(content.files[old[0]].id, old[0], appeared[digest][0]) for digest, old in lost.items()
            if len(old) == 1 and len(appeared.get(digest, ())) == 1]
