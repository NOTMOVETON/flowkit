"""Compare the files of an instance with its map."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Iterable

from ..errors import KernelError
from ..io.paths import contains, join
from ..project.tree import Instance
from .map import InstanceMap
from .scan import require_not_ignored, scan
from .service import Storage


@dataclass(frozen=True)
class Move:
    """A registered file found under another path with the same content."""

    id: str
    old: str
    new: str


@dataclass(frozen=True)
class Check:
    """Paths of an instance by status.

    ``new`` are the files that seem to be notes, ``other`` counts the rest of the unregistered ones.
    """

    unchanged: tuple[str, ...]
    changed: tuple[str, ...]
    missing: tuple[str, ...]
    moved: tuple[Move, ...]
    new: tuple[str, ...]
    other: int = 0


def is_candidate(storage: Storage, instance: Instance, content: InstanceMap, path: str) -> bool:
    """Tell whether an unregistered file seems to be a note: it lies where notes are, and nothing ignores it."""
    try:
        require_not_ignored(instance, path, content.ignore, storage.hidden(instance, content))
    except KernelError:
        return False
    return _candidates(instance, content, [path]) == [path]


def unregistered(storage: Storage, instance: Instance, content: InstanceMap) -> list[str]:
    """List the files of an instance that are not in its map and that nothing ignores."""
    return [path for path in scan(storage.project, instance, content.ignore, storage.hidden(instance, content))
            if path not in content.files]


def _candidates(instance: Instance, content: InstanceMap, paths: Iterable[str]) -> list[str]:
    """Choose the files in described folders, next to registered notes, or directly in the folder of the instance.

    The project root holds much besides notes, so being there says nothing about a file.
    """
    beside = {str(PurePosixPath(path).parent) for path in content.files} | ({"."} - {instance.path})
    return [path for path in paths if str(PurePosixPath(path).parent) in beside
            or any(contains(folder, path) for folder in content.folders)]


def compare(storage: Storage, instance: Instance, content: InstanceMap) -> Check:
    """Find out the status of every registered and unregistered file without changing the map."""
    unchanged, changed, missing = [], [], []
    for path, entry in sorted(content.files.items()):
        source = join(instance.path, path)
        digest = storage.digests.of(source)
        if digest is None:
            missing.append(path)
        elif digest == entry.digest:
            unchanged.append(path)
            storage.shadows.refresh(instance.address, entry, source)
        else:
            changed.append(path)
    new = unregistered(storage, instance, content)
    moved = _moves(storage, instance, content, missing, new)
    storage.digests.save()
    old_paths, new_paths = {move.old for move in moved}, {move.new for move in moved}
    new = [path for path in new if path not in new_paths]
    candidates = _candidates(instance, content, new)
    return Check(tuple(unchanged), tuple(changed), tuple(path for path in missing if path not in old_paths),
                 tuple(moved), tuple(candidates), len(new) - len(candidates))


def _moves(storage: Storage, instance: Instance, content: InstanceMap, missing: list[str],
           new: list[str]) -> list[Move]:
    """Pair missing and new files that alone share a digest."""
    lost: dict[str, list[str]] = {}
    for path in missing:
        lost.setdefault(content.files[path].digest, []).append(path)
    if not lost:
        return []
    appeared: dict[str, list[str]] = {}
    for path in new:
        digest = storage.digests.of(join(instance.path, path))
        if digest is not None:
            appeared.setdefault(digest, []).append(path)
    return [Move(content.files[old[0]].id, old[0], appeared[digest][0]) for digest, old in lost.items()
            if len(old) == 1 and len(appeared.get(digest, ())) == 1]
