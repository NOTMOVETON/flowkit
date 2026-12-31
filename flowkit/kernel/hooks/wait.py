"""Notice that a registered file changed: at once for one file, or by waiting for any of several."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import time
from typing import Any, Callable, Iterable, Sequence

from ..errors import KernelError
from ..io.content import Content, read_content, unified_diff
from ..io.paths import contains, join
from ..project.tree import Instance, Project
from ..storage.api import StorageService
from .rules import effective_rule

POLL_SECONDS = 0.3
_Stamp = tuple[int, int, int, int]


@dataclass(frozen=True)
class Watched:
    """A note as it was registered when the waiting began.

    ``path`` is its file in the instance and ``source`` the same file in the project.
    """

    instance: str
    id: str
    path: str
    source: str
    digest: str
    before: bytes | None


def watch(storage: StorageService, instance: Instance, note: str) -> Watched:
    """Choose a registered note, given by path or id, to wait for."""
    content = storage.maps.of(instance)
    path = content.locate(note)
    entry, source = content.files[path], join(instance.path, path)
    storage.keep_copy(instance, path)
    return Watched(instance.address, entry.id, path, source, entry.digest, storage.copy_of(instance, entry))


def _stamp(path: Path) -> _Stamp | None:
    try:
        status = path.lstat()
    except OSError:
        return None
    return status.st_ino, status.st_size, status.st_mtime_ns, status.st_ctime_ns


def wait_for_change(root: Path, notes: Sequence[Watched], deadline: float,
                    stop: Callable[[], None]) -> Watched | None:
    """Return the first note whose file has another text than registered, or ``None`` at the deadline.

    A file is read only after its times changed and then stayed the same for one poll, so that a
    save in several steps counts once and a file that is being replaced does not look deleted.
    ``stop`` is called at every poll and raises when nobody waits any more.
    """
    unread = object()
    last: dict[Watched, object] = {note: unread for note in notes}
    read: dict[Watched, object] = dict(last)
    while True:
        stop()
        for note in notes:
            stamp = _stamp(root / note.source)
            if stamp == last[note] and stamp != read[note]:
                content = read_content(root, note.source)
                if content is None or content.digest != note.digest:
                    return note
                read[note] = stamp
            last[note] = stamp
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        time.sleep(min(POLL_SECONDS, remaining))


def stamps(paths: Iterable[str]) -> dict[str, _Stamp | None]:
    """Return the times of files and, for folders, of every folder in them, where a new file leaves a trace."""
    found = {}
    for path in paths:
        inner = [place for place, _, _ in os.walk(path)] if os.path.isdir(path) else []
        found.update({item: _stamp(Path(item)) for item in (path, *inner)})
    return found


def wait_for_stir(paths: Sequence[str], before: dict[str, _Stamp | None], deadline: float,
                  stop: Callable[[], None]) -> bool:
    """Return once something in ``paths`` is not as it was and has settled, or ``False`` at the deadline."""
    last = before
    while True:
        stop()
        now = stamps(paths)
        if now != before and now == last:
            return True
        last = now
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        time.sleep(min(POLL_SECONDS, remaining))


def place_of(project: Project, given: str) -> tuple[Instance, str] | None:
    """Find the instance a path lies in, absolute or relative to the project, and the path there."""
    target = Path(os.path.abspath(project.root / given))
    if not target.is_relative_to(project.root):
        # A watcher may report the real path of a project that is reached through a link, or the reverse.
        target = Path(os.path.realpath(target.parent)) / target.name
        if not target.is_relative_to(project.root):
            return None
    path = target.relative_to(project.root)
    owners = [item for item in project.instances.values() if contains(item.path, path.as_posix())]
    if not owners:
        return None
    owner = max(owners, key=lambda item: len(Path(item.path).parts))
    return owner, path.relative_to(owner.path).as_posix()


def nothing(instance: str | None = None, path: str | None = None) -> dict[str, Any]:
    """The result for a file that did not change or is not a registered note."""
    return {"changed": False, "instance": instance, "path": path, "id": None, "edition": None, "diff": None,
            "registered": False, "watched": False}


@dataclass(frozen=True)
class Observed:
    """What was found out about a note. ``taken`` tells that the change entered the map just now."""

    result: dict[str, Any]
    taken: bool = False


def observe(storage: StorageService, instance: Instance, note: str, known: Watched | None = None) -> Observed:
    """Compare a note, given by its id, with its registered text. The caller holds the project lock.

    An edit is registered when the note has a rule: the owner is expected to edit such files.
    ``known`` reveals a change that somebody else has registered since the waiting began.
    """
    content = storage.maps.of(instance)
    if note not in content.paths:
        raise KernelError("not_registered", f"The map of {instance.address} no longer has the note {note!r}.",
                          note=note)
    path = content.paths[note]
    entry, source = content.files[path], join(instance.path, path)
    watched = effective_rule(storage.project.core, instance, content, path) is not None
    seen = {**nothing(instance.address, path), "id": note, "edition": entry.edition, "watched": watched}
    found = read_content(storage.root, source)
    if found is None:
        path, status = storage.note_status(instance, note)
        if status == "moved":
            return Observed({**seen, "changed": True, "path": path, "previous_path": seen["path"], "diff": "",
                             "registered": True}, taken=True)
        return Observed({**seen, "changed": True, "missing": True})
    if found.digest == entry.digest:
        return Observed({**seen, "diff": "", "registered": True, **_since(known, path, found)})
    seen.update(changed=True, diff=storage.diff(instance, path))
    if not watched:
        return Observed(seen)
    [done] = storage.register(instance, [path], {}, accept=True)
    seen.update(registered=True, edition=done.entry.edition)
    if done.change is not None and done.change.dependents:
        seen["dependents"] = [item.seen_from(instance.address) for item in done.change.dependents]
    return Observed(seen, taken=True)


def _since(known: Watched | None, path: str, found: Content) -> dict[str, Any]:
    """Tell what others have registered since the waiting began: another text, or else another place."""
    if known is not None and known.digest != found.digest:
        texts = known.before is not None and found.data is not None
        return {"changed": True, "diff": unified_diff(known.before, found.data, path) if texts else None}
    if known is not None and known.path != path:
        return {"changed": True, "previous_path": known.path}
    return {}
