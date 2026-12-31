"""Keep edits that were made outside a session apart from its own until the owner has decided."""

from __future__ import annotations

from typing import Any, Sequence

from ..errors import KernelError
from ..io.paths import join
from ..project.tree import Instance, Project
from ..sessions.outside import OutsideEdits
from ..storage.check import is_candidate
from ..storage.scan import note_path
from ..storage.service import Storage
from .rules import effective_rule
from .wait import place_of

_DIFF_LINES = 40
_MAX_SHOWN = 5


def outside_edits(storage: Storage, marks: OutsideEdits, instance: Instance, changed: Sequence[str]) -> list[str]:
    """Return those of the changed files that the owner has to decide about, after a check found them."""
    files = storage.maps.of(instance).files
    asked = {files[path].id: files[path].digest for path in changed if not _expected(storage, instance, path)}
    marked = marks.check(instance.path, asked)
    return [path for path in changed if files[path].id in marked]


def refuse_outside(storage: Storage, marks: OutsideEdits, instance: Instance, paths: Sequence[str]) -> None:
    """Refuse to register notes whose edit from outside nobody has decided about."""
    marked, files = marks.marked(instance.path), storage.maps.of(instance).files
    found = [path for path in dict.fromkeys(paths) if path in files
             and marked.get(files[path].id) == files[path].digest and not _expected(storage, instance, path)
             and _digest(storage, instance, path) not in (None, files[path].digest)]
    if found:
        notes = [describe_edit(storage, instance, path) for path in found[:_MAX_SHOWN]]
        names = ", ".join(found[:_MAX_SHOWN]) + (f" and {len(found) - _MAX_SHOWN} more" if len(found) > _MAX_SHOWN
                                                 else "")
        raise KernelError("changed_outside", f"Not registered, because the text was already changed when you came to "
                          f"it: {names}. {choices(instance.address, files[found[0]].id)}", notes=notes,
                          count=len(found))


def choices(address: str, note: str) -> str:
    """Say what the owner can decide."""
    return (f"Show the owner the difference and ask: `accept {address} {note}` keeps the text as it is now, "
            f"`revert {address} {note}` restores the registered text and drops every edit since, or leave it "
            "unregistered. If you made the change yourself, for example with a shell command, accept it.")


def describe_edit(storage: Storage, instance: Instance, path: str) -> dict[str, Any]:
    """Summarize the difference between a file and its registered text."""
    result: dict[str, Any] = {"path": path, "id": storage.maps.of(instance).files[path].id}
    diff = storage.diff(instance, path)
    if diff is not None:
        lines = diff.splitlines()
        body = lines[2:]
        result.update(added=sum(line.startswith("+") for line in body),
                      removed=sum(line.startswith("-") for line in body), diff="\n".join(lines[:_DIFF_LINES]))
        if len(lines) > _DIFF_LINES:
            result["diff_lines_not_shown"] = len(lines) - _DIFF_LINES
    return result


def file_status(storage: Storage, marks: OutsideEdits, given: str, *, before_edit: bool) -> dict[str, Any]:
    """Tell what one file is to the project; ``before_edit`` marks an edit that is there already.

    ``candidate`` tells whether an edit of the file may be registered without asking.
    """
    place = place_of(storage.project, given)
    if place is None or not _may_be_note(storage.project, *place):
        return {"instance": None, "path": given, "status": "none", "candidate": False}
    instance, path = place
    # All maps come from the cache, which is much faster than reading a big one again.
    content = storage.maps.all().get(instance.address) or storage.maps.of(instance)
    result: dict[str, Any] = {"instance": instance.address, "path": path}
    if path not in content.files:
        return {**result, "status": "new", "candidate": is_candidate(storage, instance, content, path)}
    entry, digest = content.files[path], _digest(storage, instance, path)
    storage.digests.save()
    status = "missing" if digest is None else "unchanged" if digest == entry.digest else "changed"
    result.update(id=entry.id, status=status, candidate=True)
    if before_edit and status == "unchanged":
        storage.shadows.refresh(instance.address, entry, join(instance.path, path))
        if entry.id in marks.marked(instance.path):
            marks.settle(instance.path, [entry.id])
    if before_edit and status == "changed" and not _expected(storage, instance, path):
        first = marks.mark(instance.path, entry.id, entry.digest)
        result["outside"] = {**describe_edit(storage, instance, path), "first": first,
                             "choices": choices(instance.address, entry.id)}
    return result


def _may_be_note(project: Project, instance: Instance, path: str) -> bool:
    try:
        return note_path(project, instance, path) == path
    except KernelError:
        return False


def _expected(storage: Storage, instance: Instance, path: str) -> bool:
    """Tell whether the note has a change rule: the owner is expected to edit such files."""
    return effective_rule(storage.project.core, instance, storage.maps.of(instance), path) is not None


def _digest(storage: Storage, instance: Instance, path: str) -> str | None:
    return storage.digests.of(join(instance.path, path))
