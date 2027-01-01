"""Notes and the borders between instances: files that crossed one, and files that two maps claim."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..io.content import read_content
from ..io.paths import join, within
from ..project.tree import Instance
from .check import unregistered
from .model import NoteMove, Origin, Registered, Transferred
from .refs import Ref
from .register import lost_entry, plan_steps, write_steps
from .transfer import HandoverInputError, carry_out, plan_handover, transfer
from .unread import unread

if TYPE_CHECKING:
    from .service import Storage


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
        owner = storage.project.owner_of_path(path)
        strange = sorted(holder for holder in holders if holder != owner)
        if strange and owner is not None and (address is None or address in (owner, *holders)):
            inside = within(folders[owner], path)
            result.append({"path": path, "belongs_to": owner,
                           "claimed_by": [str(Ref(note, holder)) for holder, note in sorted(holders.items())],
                           "resolve": [f"register {owner} {inside} --moved-from {holder}:{holders[holder]}"
                                       for holder in strange]})
    return result


def _crossed(storage: Storage, instance: Instance, paths: Sequence[str] | None = None,
             seen: Mapping[str, str] | None = None) -> list[NoteMove]:
    """Find notes whose unchanged file left the instance for another one, or came from there.

    A file is recognized when it alone is new and one lost note alone had its text. ``paths`` limits
    the search to these new files of the instance. ``seen`` gives this instance's digests from the folder scan.
    """
    def digest_of(owner: Instance, path: str) -> str | None:
        return seen.get(path) if owner is instance and seen is not None else storage.digests.of(join(owner.path, path))

    project, lost = storage.project, defaultdict(list)
    for address, content in storage.maps.all().items():
        for path, entry in content.files.items():
            if address in project.instances and not os.path.lexists(project.instances[address].folder / path):
                lost[entry.digest].append((project.instances[address], path))
    if not lost:
        return []
    if paths is not None and not {digest_of(instance, path) for path in paths} & lost.keys():
        return []
    new = defaultdict(list)
    for other in (item for item in project.instances.values() if item.address not in storage.maps.errors):
        content = storage.maps.of(other)
        for path in unregistered(storage, other, content):
            digest = digest_of(other, path)
            if digest in lost:
                new[digest].append((other, path))
    storage.digests.save()
    moves = [NoteMove(*lost[digest][0], *found[0]) for digest, found in new.items()
             if len(found) == 1 and len(lost[digest]) == 1]
    return [move for move in moves if move.source is not move.target and instance in (move.source, move.target)
            and (paths is None or move.target is instance and move.new_path in paths)]


def _moved_note(storage: Storage, target: Instance, path: str, former: str) -> NoteMove | None:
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


def follow(storage: Storage, instance: Instance) -> list[dict[str, Any]]:
    """Hand over the notes whose files crossed the border of an instance and describe them.

    Nobody has asked for it, so while a damaged file may refer to these notes, or have the lost note
    itself, they simply stay where they are until a later check.
    """
    moves = _crossed(storage, instance)
    if not moves or any(item.file is not None for item in unread(storage)):
        return []
    return _described(moves, transfer(storage, moves))


def arrivals(storage: Storage, instance: Instance, paths: Sequence[str], moved_from: str | None,
             values: Mapping[str, Any], *, accept: bool, force: bool) -> list[dict[str, Any]]:
    """Hand over the notes that came from other instances to the paths being registered.

    The registration that follows is checked first, so that a refusal leaves the notes where they are.
    """
    found = [storage.note_path(instance, path) for path in paths]
    move = _moved_note(storage, instance, found[0], moved_from) if moved_from is not None else None
    new = [path for path in found if path not in storage.maps.of(instance).files]
    moves = [move] if move is not None else _crossed(storage, instance, new) if new else []
    if not moves:
        return []
    planned = plan_handover(storage, moves)
    former = {note: old for old, (address, note) in planned.done.names.items() if address == instance.address}
    plan_steps(storage, instance, planned.maps.get(instance.address, storage.maps.of(instance)), found, values,
               accept=accept, force=force, former=former)
    return _described(moves, carry_out(storage, planned))


def register_folder_files(storage: Storage, instance: Instance, named: Sequence[str], new: Sequence[str],
                          edited: Collection[str], values: Mapping[str, Any], seen: Mapping[str, str],
                          ) -> tuple[list[Registered], list[dict[str, Any]], dict[str, KernelError]]:
    """Plan the whole command before writing. Only files found through folders may be skipped."""
    required = set(named)
    folder_edits = set(edited) - required
    paths = dict.fromkeys((*named, *new, *edited))
    original = storage.maps.of(instance)
    fresh = [path for path in paths if path not in original.files]
    moves = _crossed(storage, instance, fresh, seen) if fresh else []
    skipped: dict[str, KernelError] = {}
    while True:
        try:
            handover = plan_handover(storage, moves) if moves else None
        except HandoverInputError as exc:
            if exc.path in required:
                raise
            skipped[exc.path] = exc
            moves = [move for move in moves if move.new_path != exc.path]
            continue
        content = handover.maps.get(instance.address, original) if handover else original
        remaining = [path for path in paths if path not in skipped]
        content, steps = plan_steps(storage, instance, content, remaining, values, accept=False, force=False,
                                    edited=folder_edits, required=required, skipped=skipped)
        for move in moves:
            path = move.new_path
            if path not in skipped and content.files[path].digest != seen[path]:
                exc = KernelError("file_error", f"{path} changed while its move was being checked. Register it again.",
                                  path=path)
                if path in required:
                    raise exc
                skipped[path] = exc
        ready = [move for move in moves if move.new_path not in skipped]
        if ready == moves:
            break
        # A skipped arrival must stay in its old map. Keep the original move matches for the other paths.
        moves = ready
    crossed = _described(moves, carry_out(storage, handover)) if handover else []
    return write_steps(storage, instance, content, steps), crossed, skipped


def origin(storage: Storage, instance: Instance, path: str, note: str | None, moved_from: str | None) -> Origin | None:
    """Find the note that a file being registered is, when it lay elsewhere before.

    ``note`` is the id given for it and ``moved_from`` its former path or name. A file whose text is
    registered elsewhere is found without them.
    """
    file = join(instance.path, path)
    move = _moved_note(storage, instance, path, moved_from) if moved_from is not None else None
    if move is not None:
        return Origin(move.source, move.old_path, file)
    content, found = storage.maps.of(instance), read_content(storage.root, file)
    if found is None or path in content.files:
        return None
    former = lost_entry(instance, content, found, note, moved_from)
    return Origin(instance, former, file) if former is not None else None


def _described(moves: Sequence[NoteMove], done: Transferred) -> list[dict[str, Any]]:
    """Describe notes that were handed over, each with its former and its present name."""
    return [{"from": str(Ref(old[1], old[0])), "to": str(Ref(new[1], new[0])),
             "path": str(Path(move.target.path) / move.new_path)}
            for move, (old, new) in zip(moves, done.names.items())]


def enclosed(storage: Storage, outer: Instance, inner: Instance) -> list[NoteMove]:
    """Return the notes in the map of ``outer`` whose files belong to ``inner``, which lies in its folder."""
    result = []
    for path in storage.maps.of(outer).files:
        whole = join(outer.path, path)
        if (storage.project.owner_of_path(whole) == inner.address
                and not any((storage.root / whole).is_relative_to(place) for place in inner.places.values())):
            result.append(NoteMove(outer, path, inner, within(inner.path, whole)))
    return result
