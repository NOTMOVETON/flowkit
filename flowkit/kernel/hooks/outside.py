"""Keep edits that were made outside a session apart from its own until the owner has decided."""

from __future__ import annotations

from typing import Any, Sequence

from ..errors import KernelError
from ..io.content import read_content, unified_diff
from ..project.tree import Instance
from ..sessions.outside import OutsideEdits
from ..storage.api import Origin, Ref, StorageService
from .rules import effective_rule
from .wait import place_of

_DIFF_LINES = 40
_MAX_SHOWN = 5


def outside_edits(storage: StorageService, marks: OutsideEdits, instance: Instance,
                  changed: Sequence[str], missing: Sequence[str]) -> list[str]:
    """Return those of the changed files that the owner has to decide about, after a check found them."""
    files = storage.maps.of(instance).files
    asked = {files[path].id: files[path].digest for path in changed if not _expected(storage, instance, path)}
    marked = marks.check(instance.path, asked, [files[path].id for path in missing])
    return [path for path in changed if files[path].id in marked]


def first_look(storage: StorageService, marks: OutsideEdits, instance: Instance) -> None:
    """Mark the edits that are there when a session gets to work in an instance whose entry it was not given."""
    if marks.looked(instance.path):
        return
    # The executor got no entry. Establish its baseline without moving files or firing change rules.
    digests, files = storage.file_digests(instance), storage.maps.of(instance).files
    outside_edits(storage, marks, instance,
                  [path for path, entry in files.items() if digests.get(path, entry.digest) != entry.digest],
                  [path for path in files if path not in digests])


def refuse_outside(storage: StorageService, marks: OutsideEdits, instance: Instance, paths: Sequence[str],
                   origin: Origin | None = None) -> None:
    """Refuse to register notes whose edit from outside nobody has decided about.

    ``origin`` is the note that the only one of ``paths`` was before it moved here.
    """
    if origin is not None:
        _refuse_moved(storage, marks, instance, paths[0], origin)
    files = storage.maps.of(instance).files
    changed = {path: files[path] for path in dict.fromkeys(paths) if path in files
               and storage.file_state(instance, path) == "changed" and not _expected(storage, instance, path)}
    marks.meet(instance.path, {entry.id: entry.digest for entry in changed.values()})
    marked = marks.marked(instance.path)
    found = [path for path, entry in changed.items() if marked.get(entry.id) == entry.digest]
    if found:
        notes = [describe_edit(storage, instance, path) for path in found[:_MAX_SHOWN]]
        names = ", ".join(found[:_MAX_SHOWN]) + (f" and {len(found) - _MAX_SHOWN} more" if len(found) > _MAX_SHOWN
                                                 else "")
        raise KernelError("changed_outside", f"Not registered, because the text was already changed when you came to "
                          f"it: {names}. {choices(instance.address, files[found[0]].id)}", notes=notes,
                          count=len(found))


def _refuse_moved(storage: StorageService, marks: OutsideEdits, instance: Instance, path: str,
                  origin: Origin) -> None:
    """Refuse to register a moved file whose note had an edit from outside before it was moved."""
    source, former = origin.instance, origin.path
    # The file is already at its destination. Its edition, rule and outside mark are still at the source.
    entry, now = storage.maps.of(source).files[former], read_content(storage.root, origin.file)
    if now is None or now.digest == entry.digest or _expected(storage, source, former):
        return
    marks.meet(source.path, {entry.id: entry.digest})
    if marks.marked(source.path).get(entry.id) != entry.digest:
        return
    before = storage.copy_of(source, entry)
    diff = unified_diff(before, now.data, former) if before is not None and now.data is not None else None
    given = former if source is instance else str(Ref(entry.id, source.address))
    raise KernelError("changed_outside", f"Not registered, because the text of {given} was already changed when you "
                      f"came to it, before it moved to {path}. Show the owner the difference and ask: `accept "
                      f"{instance.address} {path} --moved-from {given}` keeps the text as it is now, `revert "
                      f"{source.address} {entry.id}` restores the registered text at {former}, or leave it "
                      "unregistered.", notes=[{"path": path, "id": entry.id, "moved_from": given, **_summary(diff)}],
                      count=1)


def choices(address: str, note: str) -> str:
    """Say what the owner can decide."""
    return (f"Show the owner the difference and ask: `accept {address} {note}` keeps the text as it is now, "
            f"`revert {address} {note}` restores the registered text and drops every edit since, or leave it "
            "unregistered. If you made the change yourself, for example with a shell command, accept it.")


def describe_edit(storage: StorageService, instance: Instance, path: str) -> dict[str, Any]:
    """Summarize the difference between a file and its registered text."""
    result: dict[str, Any] = {"path": path, "id": storage.maps.of(instance).files[path].id}
    return {**result, **_summary(storage.diff(instance, path))}


def _summary(diff: str | None) -> dict[str, Any]:
    """Count the lines of a difference and show its beginning."""
    if diff is None:
        return {}
    lines = diff.splitlines()
    body = lines[2:]
    return {"added": sum(line.startswith("+") for line in body), "removed": sum(line.startswith("-") for line in body),
            "diff": "\n".join(lines[:_DIFF_LINES]),
            **({"diff_lines_not_shown": len(lines) - _DIFF_LINES} if len(lines) > _DIFF_LINES else {})}


def file_status(storage: StorageService, marks: OutsideEdits, given: str, *, before_edit: bool) -> dict[str, Any]:
    """Tell what one file is to the project; ``before_edit`` marks an edit that is there already.

    ``candidate`` tells whether an edit of the file may be registered without asking.
    """
    place = place_of(storage.project, given)
    if place is None or not _may_be_note(storage, *place):
        return {"instance": None, "path": given, "status": "none", "candidate": False}
    instance, path = place
    # All maps come from the cache, which is much faster than reading a big one again.
    content = storage.maps.all().get(instance.address) or storage.maps.of(instance)
    result: dict[str, Any] = {"instance": instance.address, "path": path}
    if path not in content.files:
        return {**result, "status": "new", "candidate": storage.is_candidate(instance, path)}
    entry, status = content.files[path], storage.file_state(instance, path)
    result.update(id=entry.id, status=status, candidate=True)
    if before_edit and status == "unchanged":
        storage.keep_copy(instance, path)
        if entry.id in marks.marked(instance.path):
            marks.settle(instance.path, [entry.id])
        marks.prepare_edit(instance.path, entry.id, entry.digest)
    if before_edit and status == "changed" and not _expected(storage, instance, path):
        first = marks.mark(instance.path, entry.id, entry.digest)
        result["outside"] = {**describe_edit(storage, instance, path), "first": first,
                             "choices": choices(instance.address, entry.id)}
    return result


def _may_be_note(storage: StorageService, instance: Instance, path: str) -> bool:
    try:
        return storage.note_path(instance, path) == path
    except KernelError:
        return False


def _expected(storage: StorageService, instance: Instance, path: str) -> bool:
    """Tell whether the note has a change rule: the owner is expected to edit such files."""
    return effective_rule(storage.project.core, instance, storage.maps.of(instance), path) is not None
