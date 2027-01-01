"""Bring the map in line with the files: check, register, accept and revert.

Every function changes only the entries it was asked about. The caller holds the project lock and
calls :meth:`Storage.publish` after releasing it.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Collection, Mapping, Sequence

from ..errors import KernelError
from ..io.content import Content, read_content
from ..io.files import checked_path, write_bytes
from ..io.paths import join, relative_path
from ..project.tree import Instance
from . import archive
from .check import compare
from .describe import apply_fields, check_rename
from .links import change_of
from .map import Entry, InstanceMap, default_id
from .model import Change, Check, Event, Name, Registered
from .scan import require_not_ignored

if TYPE_CHECKING:
    from .service import Storage


def _current(storage: Storage, instance: Instance, path: str) -> Content:
    found = read_content(storage.root, join(instance.path, path))
    if found is None:
        raise KernelError("missing_file", f"No regular file at {path} in {instance.address}.", path=path)
    return found


def lost_entry(instance: Instance, content: InstanceMap, found: Content,
                wanted_id: str | None, moved_from: str | None) -> str | None:
    """Return the old path of a file that moved to a path being registered.

    The file is recognized by its content, or by its old path or id when the caller names one.
    """
    former = relative_path(moved_from, "former path") if moved_from is not None else None
    if former is not None and former in content.files:
        same = [former]
    elif wanted_id is not None:
        same = [content.paths[wanted_id]] if wanted_id in content.paths else []
    else:
        same = [path for path, entry in content.files.items() if entry.digest == found.digest]
    lost = []
    for path in same:
        try:
            checked_path(instance.folder / path, directory=False)
        except KernelError as exc:
            if exc.code not in ("missing_file", "invalid_path"):
                raise
            lost.append(path)
    return lost[0] if len(lost) == 1 else None


@dataclass(frozen=True)
class _Step:
    """One planned registration. ``previous_path`` is set when the file moved."""

    content: Content
    entry: Entry
    event: Event | None
    previous: Entry | None = None
    previous_path: str | None = None
    before: bytes | None = None


def register(storage: Storage, instance: Instance, paths: Sequence[str], values: Mapping[str, Any], *,
             accept: bool = False, force: bool = False, moved_from: str | None = None) -> list[Registered]:
    """Register new files and edits, all or none. ``accept`` takes only notes that are in the map,
    or with ``moved_from`` the file that such a note is now.

    ``values`` may set ``id``, ``type`` and ``about``. An ``id`` of a note whose file is gone tells
    that the file was moved and edited, and so does ``moved_from``, its former path; a former path
    that was no note changes nothing. ``force`` takes new files that the map or git ignores.
    """
    content, steps = plan_steps(storage, instance, storage.maps.of(instance), paths, values, accept=accept,
                                force=force, moved_from=moved_from)
    return write_steps(storage, instance, content, steps)


def write_steps(storage: Storage, instance: Instance, content: InstanceMap,
                steps: Mapping[str, _Step]) -> list[Registered]:
    """Write a registration that was checked in full against the current map."""
    if any(step.event for step in steps.values()):
        storage.maps.save(instance, content)
    names = {(instance.address, step.previous.id): (instance.address, step.entry.id) for step in steps.values()
             if step.previous is not None and step.previous.id != step.entry.id}
    for address, note in names:
        storage.shadows.remove(address, note)
    storage.renamed(names)
    for step in steps.values():
        storage.shadows.store(instance.address, step.entry.id, step.content)
    changes = {path: change_of(storage, instance, step.event, path, step.entry, step.previous, step.previous_path,
                               step.before)
               for path, step in steps.items() if step.event}
    storage.record(changes.values())
    return [Registered(instance, path, step.entry, changes.get(path)) for path, step in steps.items()]


def plan_steps(storage: Storage, instance: Instance, content: InstanceMap, paths: Sequence[str],
               values: Mapping[str, Any], *, accept: bool, force: bool, moved_from: str | None = None,
               former: Mapping[str, Name] = MappingProxyType({}), edited: Collection[str] = (),
               required: Collection[str] = (), skipped: dict[str, KernelError] | None = None,
               ) -> tuple[InstanceMap, dict[str, _Step]]:
    """Check a whole registration against ``content`` without writing and return the map it leads to.

    ``former`` gives, by id, the names that notes in ``content`` have before they are handed over.
    For a folder, record refusals to read individual inputs in ``skipped``. ``required`` paths
    were named explicitly and must succeed. ``edited`` paths keep their map fields.
    """
    steps: dict[str, _Step] = {}
    new_paths = (not accept or moved_from is not None) and any(path not in content.files for path in paths)
    hidden = storage.hidden(instance, content) if new_paths and not force else ()
    for given in paths:
        try:
            path = content.locate(given) if accept and moved_from is None else storage.note_path(instance, given)
            if path in steps:
                continue
            if not force and path not in content.files:
                require_not_ignored(instance, path, content.ignore, hidden)
            found = _current(storage, instance, path)
        except KernelError as exc:
            if skipped is None or given in required or exc.code not in {
                "file_error", "missing_file", "ignored_path", "invalid_path",
            }:
                raise
            skipped[given] = exc
            continue
        step = _plan(storage, instance, content, path, found, {} if path in edited else values, accept, moved_from,
                     former)
        steps[path] = step
        content = content.with_file(path, step.entry, moved_from=step.previous_path)
    return content, steps


def _plan(storage: Storage, instance: Instance, content: InstanceMap, path: str, found: Content,
          values: Mapping[str, Any], accept: bool, moved_from: str | None, former: Mapping[str, Name]) -> _Step:
    old = path if path in content.files else lost_entry(instance, content, found, values.get("id"), moved_from)
    if old is None:
        entry = apply_fields(storage, instance, content, Entry(default_id(path, content.paths), found.digest), values)
        # An id used before may still have pinned editions; their numbers are never used again.
        return _Step(found, replace(entry, edition=archive.last_edition(storage, instance, entry.id) + 1), "new")
    previous = content.files[old]
    entry = apply_fields(storage, instance, content, previous, values)
    check_rename(storage, instance, previous, entry.id, former.get(previous.id))
    event: Event | None = "described" if entry != previous else None
    before = None
    if previous.digest != found.digest:
        event = "accepted" if accept else "changed"
        entry = replace(entry, edition=previous.edition + 1, digest=found.digest)
        before = storage.shadows.read(instance.address, previous)
    if old != path:
        return _Step(found, entry, "moved", previous, old, before)
    return _Step(found, entry, event, previous, before=before)


def check(storage: Storage, instance: Instance) -> tuple[Check, list[Change]]:
    """Compare files with the map and follow moved files. Return the moves as changes too."""
    before = storage.maps.of(instance)
    result = compare(storage, instance, before)
    content = before
    for move in result.moved:
        content = content.with_file(move.new, content.files[move.old], moved_from=move.old)
    if result.moved:
        storage.maps.save(instance, content)
    moves = [change_of(storage, instance, "moved", move.new, content.files[move.new], before.files[move.old], move.old)
             for move in result.moved]
    storage.record(moves)
    storage.record(_found(storage, instance, path, content.files[path]) for path in result.changed)
    return result, moves


def _found(storage: Storage, instance: Instance, path: str, entry: Entry) -> Change:
    return change_of(storage, instance, "found", path, entry, before=storage.shadows.read(instance.address, entry))


def note_status(storage: Storage, instance: Instance, note: str) -> tuple[str, str]:
    """Check one note by id and return its path and status. A missing file is looked for elsewhere."""
    path = storage.maps.of(instance).paths[note]
    entry = storage.maps.of(instance).files[path]
    source = join(instance.path, path)
    digest = storage.digests.of(source)
    storage.digests.save()
    if digest is None:
        result, _ = check(storage, instance)
        moved = next((move.new for move in result.moved if move.id == note), None)
        return (moved, "moved") if moved else (path, "missing")
    if digest == entry.digest:
        storage.shadows.refresh(instance.address, entry, source)
        return path, "unchanged"
    storage.record([_found(storage, instance, path, entry)])
    return path, "changed"


def revert(storage: Storage, instance: Instance, notes: Sequence[str]) -> list[tuple[str, bool]]:
    """Restore registered texts. Return each path and whether the file had to be written."""
    content = storage.maps.of(instance)
    planned = {}
    for path in dict.fromkeys(content.locate(note) for note in notes):
        entry = content.files[path]
        found = read_content(storage.root, join(instance.path, path))
        same = found is not None and found.digest == entry.digest
        text = None if same else storage.shadows.read(instance.address, entry)
        if not same and text is None:
            raise KernelError("no_shadow", f"This machine has no copy of the registered text of {path}. Look in git"
                              + (", or accept the current text." if found is not None else
                                 ", or forget the note if its file is gone for good."), path=path)
        planned[path] = text
    for path, text in planned.items():
        if text is not None:
            write_bytes(storage.root, join(instance.path, path), text)
    return [(path, text is not None) for path, text in planned.items()]
