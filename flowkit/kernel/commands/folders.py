"""Registering whole folders: which files of them are taken and which wait for the owner."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Collection, Mapping, Sequence

from ..errors import KernelError
from ..hooks.outside import choices, outside_edits, refuse_outside
from ..io.paths import contains, relative_path
from ..project.tree import Instance
from ..sessions.outside import OutsideEdits
from ..storage.api import StorageService

_MAX_NAMED = 20
# They describe one note, or take what the ignore rules leave out.
_SINGLE = ("id", "about", "moved_from", "force")


@dataclass(frozen=True)
class FolderFiles:
    """The files below some folders. ``outside`` were edited by somebody else and are left alone."""

    new: tuple[str, ...]
    edited: tuple[str, ...]
    outside: tuple[str, ...]
    unchanged: int
    digests: Mapping[str, str]
    skipped: Mapping[str, KernelError]
    unavailable: Mapping[str, KernelError]

    def described(self, storage: StorageService, instance: Instance) -> dict[str, Any]:
        """Count what a registration of the folders did not touch, and say what to do with outside edits."""
        result: dict[str, Any] = {"unchanged": self.unchanged} if self.unchanged else {}
        if self.outside:
            note = storage.maps.of(instance).files[self.outside[0]].id
            result["changed_outside"] = {
                "count": len(self.outside), "paths": list(self.outside[:_MAX_NAMED]),
                "message": "Not registered, because the text was already changed when you came to it. "
                           + choices(instance.address, note)}
        return result


def describe_skipped(skipped: Mapping[str, KernelError]) -> dict[str, Any]:
    """Count the skipped files, with the path and reason for each one shown."""
    if not skipped:
        return {}
    files = [{"path": path, "code": skipped[path].code, "message": skipped[path].message}
             for path in sorted(skipped)[:_MAX_NAMED]]
    return {"skipped": {"count": len(skipped), "files": files,
                        "message": "Resolve each file's problem, then register it again."}}


def split_folders(storage: StorageService, instance: Instance, paths: Sequence[str],
                  options: Collection[str]) -> tuple[list[str], list[str]]:
    """Divide the paths of a registration into files and folders; ``.`` is the whole instance.

    ``options`` names the arguments that were given, some of which make sense only for a file.
    """
    files, folders = [], []
    for given in paths:
        path = relative_path(given, "note path")
        if path != ".":
            path = storage.note_path(instance, given)
        (folders if (instance.folder / path).is_dir() else files).append(path)
    wrong = [name for name in _SINGLE if name in options]
    if folders and wrong:
        raise KernelError("invalid_request", f"{folders[0]} is a folder; {', '.join(wrong)} can only be given for "
                          "files. Register the folder without that, then use describe for single notes.",
                          folder=folders[0], arguments=wrong)
    return files, folders


def files_below(storage: StorageService, marks: OutsideEdits, instance: Instance,
                folders: Sequence[str], named: Sequence[str]) -> FolderFiles:
    """Sort the files below folders by what a registration does with them.

    Nobody has named the edited ones, so edits that the session has not made itself are not taken. Therefore
    this counts as a check of the instance.
    """
    failed: dict[str, KernelError] = {}
    registered, digests = storage.maps.of(instance).files, storage.file_digests(instance, failed=failed)
    changed = [path for path in registered if path in digests and digests[path] != registered[path].digest]
    unread = [path for path in registered if path in failed]
    missing = [path for path in registered if path not in digests and path not in failed]
    # An unread file did not give the session a baseline for its next edit.
    outside = set(outside_edits(storage, marks, instance, [*changed, *unread], missing))
    named_outside = [path for path in named if path in outside and path in digests]
    if named_outside:
        refuse_outside(storage, marks, instance, named_outside)
    named_paths = set(named)
    wanted = [path for path in digests if path not in named_paths and any(contains(folder, path) for folder in folders)]
    edited = [path for path in wanted if path in registered and path in changed]
    new = tuple(path for path in wanted if path not in registered)
    skipped = {path: exc for path, exc in failed.items() if any(contains(folder, path) for folder in folders)}
    return FolderFiles(new=new, edited=tuple(path for path in edited if path not in outside),
                       outside=tuple(path for path in edited if path in outside),
                       unchanged=len(wanted) - len(new) - len(edited), digests=digests, skipped=skipped,
                       unavailable=failed)
