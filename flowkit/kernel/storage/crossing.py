"""Notes and the borders between instances: files that crossed one, and files that two maps claim."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
import os
from pathlib import Path
from typing import Any

from ..errors import KernelError
from ..io.paths import contains, join
from ..project.tree import Instance, Project
from .check import unregistered
from .refs import Ref
from .relink import Rewriter
from .service import Storage
from .transfer import NoteMove, Transferred, transfer


def owner_of_path(project: Project, path: str, *, but: str | None = None) -> str | None:
    """Return the address of the innermost connected folder around a project path, leaving out ``but``."""
    around = [(folder, address) for folder, address in project.addresses.items()
              if address != but and contains(folder, path) and folder != path]
    return max(around, key=lambda item: len(item[0]) if item[0] != "." else 0)[1] if around else None


def within(outer: str, path: str) -> str:
    """Write a project path relative to the folder ``outer`` that contains it."""
    return path if outer == "." else path[len(outer) + 1:]


def claims(storage: Storage, address: str | None = None) -> list[dict[str, Any]]:
    """List files that several maps have, or a map although they lie in the folder of another instance.

    ``address`` limits the list to what concerns one instance.
    """
    folders = {owner: path for path, owner in storage.project.addresses.items()}
    found: dict[str, dict[str, str]] = defaultdict(dict)
    for owner, content in storage.maps.all().items():
        for path, entry in content.files.items():
            found[join(folders[owner], path)][owner] = entry.id
    result = []
    for path, holders in sorted(found.items()):
        owner = owner_of_path(storage.project, path)
        strange = sorted(holder for holder in holders if holder != owner)
        if strange and owner is not None and (address is None or address in (owner, *holders)):
            inside = within(folders[owner], path)
            result.append({"path": path, "belongs_to": owner,
                           "claimed_by": [str(Ref(note, holder)) for holder, note in sorted(holders.items())],
                           "resolve": [f"register {owner} {inside} --moved-from {holder}:{holders[holder]}"
                                       for holder in strange]})
    return result


def crossed(storage: Storage, instance: Instance, paths: Sequence[str] | None = None) -> list[NoteMove]:
    """Find notes whose unchanged file left the instance for another one, or came from there.

    A file is recognized when it alone is new and one lost note alone had its text. ``paths`` limits
    the search to these new files of the instance.
    """
    project, lost = storage.project, defaultdict(list)
    for address, content in storage.maps.all().items():
        for path, entry in content.files.items():
            if address in project.instances and not os.path.lexists(project.instances[address].folder / path):
                lost[entry.digest].append((project.instances[address], path))
    if not lost or storage.maps.errors:
        return []
    if paths is not None and not {storage.digests.of(join(instance.path, path)) for path in paths} & lost.keys():
        return []
    new = defaultdict(list)
    for other in project.instances.values():
        content = storage.maps.of(other)
        for path in unregistered(storage, other, content):
            digest = storage.digests.of(join(other.path, path))
            if digest in lost:
                new[digest].append((other, path))
    storage.digests.save()
    moves = [NoteMove(*lost[digest][0], *found[0]) for digest, found in new.items()
             if len(found) == 1 and len(lost[digest]) == 1]
    return [move for move in moves if move.source is not move.target and instance in (move.source, move.target)
            and (paths is None or move.target is instance and move.new_path in paths)]


def moved_note(storage: Storage, target: Instance, path: str, former: str) -> NoteMove | None:
    """Understand ``former`` as ``<address>:<id or path>``, a note of another instance that is now at ``path``.

    ``None`` when it is no such name, but a path in the same instance.
    """
    address, colon, note = former.partition(":")
    if not colon or address not in storage.project.addresses.values() or address == target.address:
        return None
    source = storage.project.instance(address)
    old = storage.maps.of(source).locate(note)
    before, now = join(source.path, old), join(target.path, path)
    if before != now and os.path.lexists(storage.root / before):
        raise KernelError("invalid_request", f"{former} still has its file {before}, so it was not moved.",
                          note=former, path=before)
    return NoteMove(source, old, target, path)


def follow(storage: Storage, instance: Instance, rewriters: Sequence[Rewriter],
           paths: Sequence[str] | None = None) -> list[dict[str, Any]]:
    """Hand over the notes whose files crossed the border of an instance and describe them."""
    moves = crossed(storage, instance, paths)
    return described(moves, transfer(storage, moves, rewriters))


def described(moves: Sequence[NoteMove], done: Transferred) -> list[dict[str, Any]]:
    """Describe notes that were handed over, each with its former and its present name."""
    return [{"from": str(Ref(old[1], old[0])), "to": str(Ref(new[1], new[0])),
             "path": str(Path(move.target.path) / move.new_path)}
            for move, (old, new) in zip(moves, done.names.items())]


def enclosed(storage: Storage, outer: Instance, inner: Instance) -> list[NoteMove]:
    """Return the notes in the map of ``outer`` whose files belong to ``inner``, which lies in its folder."""
    result = []
    for path in storage.maps.of(outer).files:
        whole = join(outer.path, path)
        if (owner_of_path(storage.project, whole) == inner.address
                and not any((storage.root / whole).is_relative_to(place) for place in inner.places.values())):
            result.append(NoteMove(outer, path, inner, within(inner.path, whole)))
    return result
