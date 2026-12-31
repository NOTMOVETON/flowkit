"""New files in folders with a change rule that nobody has registered yet."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Container, Iterable, Iterator

from ..io.content import read_content
from ..io.paths import join
from ..project.tree import Instance
from ..storage.api import InstanceMap, StorageService
from .changelog import Event
from .news import tell
from .noticed import Noticed
from .rules import folder_rule, is_urgent
from .texts import arrival_text

if TYPE_CHECKING:
    from ..api import Kernel


def ruled_folders(instance: Instance, content: InstanceMap) -> list[Path]:
    """Return the existing folders with a change rule, by their full paths."""
    return [instance.folder / path for path, folder in content.folders.items()
            if folder.on_change and (instance.folder / path).is_dir()]


def _files(folder: Path) -> Iterator[Path]:
    for place, folders, files in os.walk(folder):
        folders[:] = sorted(name for name in folders if not name.startswith("."))
        yield from (Path(place) / name for name in sorted(files))


def _unregistered(storage: StorageService, instance: Instance, folders: Iterable[Path],
                  known: Container[str] = ()) -> Iterator[tuple[str, str]]:
    """Go through files that could be notes and are none, with the digests of their texts."""
    files = storage.maps.of(instance).files
    for path in {file.relative_to(instance.folder).as_posix(): None for folder in folders for file in _files(folder)}:
        if path in files or path in known or not storage.is_candidate(instance, path):
            continue
        text = read_content(storage.root, join(instance.path, path))
        if text is not None:
            yield path, text.digest


def settle_arrivals(kernel: Kernel, storage: StorageService, instance: Instance, folder: str) -> None:
    """Take what is in a folder now for known, because it has only just got its rule."""
    noticed = Noticed(kernel.database)
    for path, digest in list(_unregistered(storage, instance, [instance.folder / folder])):
        noticed.first(instance.path, path, digest)


def notice_arrivals(kernel: Kernel, storage: StorageService, instance: Instance) -> None:
    """Report every file that is new in a folder with a rule, once."""
    content, noticed = storage.maps.of(instance), Noticed(kernel.database)
    folders = ruled_folders(instance, content)
    if not folders:
        return
    known = noticed.paths(instance.path)
    noticed.forget(instance.path, [path for path in known if path not in content.files
                                   and not (instance.folder / path).exists()])
    for path, digest in _unregistered(storage, instance, folders, known):
        if not noticed.first(instance.path, path, digest):
            continue
        rule = folder_rule(content, path)
        report = {"instance": instance.address, "path": path, "new": True, "changed": True, "registered": False,
                  **({"urgent": True} if is_urgent(rule) else {})}
        hint = rule.get("hint") if isinstance(rule, dict) else None
        tell(kernel, Event(instance.path, "file", path, "", {**report, "text": arrival_text(report, hint)}), {})
