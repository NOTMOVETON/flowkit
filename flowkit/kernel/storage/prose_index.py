"""Find the notes that prose links lead to and compare them with the links of the map."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import PurePosixPath
import posixpath
from typing import TYPE_CHECKING, Any, Iterator, Literal
import unicodedata

from ..errors import KernelError
from ..io.files import read_text
from ..io.paths import join
from ..project.tree import Instance
from .map import Entry
from .prose import MARKDOWN, ProseLink, extract
from .refs import Ref, parse_ref
from .scan import scan

if TYPE_CHECKING:
    from .service import Storage


@dataclass(frozen=True)
class Note:
    """A registered note anywhere in the project. ``path`` is relative to its instance."""

    address: str
    folder: str
    path: str
    entry: Entry

    @property
    def project_path(self) -> str:
        """The path relative to the project."""
        return join(self.folder, self.path)


Outcome = Literal["file", "missing", "ambiguous", "outside"]


def _key(value: str) -> str:
    """Compare names the way people read them: any letter case, composed or decomposed letters."""
    return unicodedata.normalize("NFC", value).casefold()


def _name_keys(path: str) -> set[str]:
    file = PurePosixPath(path)
    return {_key(file.name), _key(file.stem)}


def _named(name: str, path: str) -> bool:
    """Tell whether ``[[name]]``, possibly with folders, can mean the file at ``path``."""
    wanted = "/" + _key(name)
    return any(("/" + _key(form)).endswith(wanted) for form in (path, str(PurePosixPath(path).with_suffix(""))))


class ProseIndex:
    """All registered notes of a project by path and by name. Build it after maps are saved."""

    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.notes: list[Note] = []
        self._paths: dict[str, Note] = {}
        self._names: dict[str, list[Note]] = {}
        self._files: set[str] | None = None
        self._links: dict[str, list[ProseLink]] = {}
        folders = {address: path for path, address in storage.project.addresses.items()}
        # Inner instances come last, so that a file belongs to the innermost one.
        for address in sorted(storage.maps.all(), key=lambda item: len(folders[item])):
            for path, entry in storage.maps.all()[address].files.items():
                note = Note(address, folders[address], path, entry)
                self.notes.append(note)
                self._paths[unicodedata.normalize("NFC", note.project_path)] = note
                for key in _name_keys(path) | {_key(entry.id)}:
                    self._names.setdefault(key, []).append(note)

    def links(self, note: Note) -> list[ProseLink]:
        """Return the prose links of a note. Files that are not Markdown text have none."""
        if note.project_path not in self._links:
            self._links[note.project_path] = self._read_links(note)
        return self._links[note.project_path]

    def _read_links(self, note: Note) -> list[ProseLink]:
        if not note.path.lower().endswith(MARKDOWN):
            return []
        try:
            return extract(read_text(self.storage.root, note.project_path))
        except KernelError as exc:
            if exc.code in ("missing_file", "invalid_path", "invalid_utf8", "file_too_large"):
                return []
            raise

    def find(self, note: Note, link: ProseLink) -> Note | Outcome:
        """Find what a link written in ``note`` leads to."""
        if link.kind == "path":
            path = target_path(note, link)
            if path is None:
                return "outside"
            found = self._paths.get(unicodedata.normalize("NFC", path))
            return found or ("file" if os.path.exists(self.storage.root / path) else "missing")
        candidates = self._names.get(_key(link.target.rpartition("/")[2]), [])
        for group in ([item for item in candidates if item.address == note.address], candidates):
            result = self._pick(link.target, group)
            if result is not None:
                return result
        return "file" if self._unregistered(link.target) else "missing"

    @staticmethod
    def _pick(name: str, notes: list[Note]) -> Note | Literal["ambiguous"] | None:
        by_name = [note for note in notes if _named(name, note.path)]
        by_id = [note for note in notes if _key(note.entry.id) == _key(name)]
        if len(by_name) > 1:
            by_name = [note for note in by_name if note in by_id] or by_name
        found = by_name or by_id
        if not found:
            return None
        return found[0] if len(found) == 1 else "ambiguous"

    def _unregistered(self, name: str) -> bool:
        """Tell whether ``[[name]]`` can mean a file that is not registered yet."""
        if self._files is None:
            project = self.storage.project
            self._files = {path for instance in project.instances.values()
                           if instance.address in self.storage.maps.all()
                           for path in scan(project, instance, ())}
        return any(_named(name, path) for path in self._files)

    def report(self, instance: Instance, path: str) -> dict[str, list[dict[str, Any]]]:
        """Compare the prose of a note with the map.

        ``unlinked_prose`` leads to notes without any relation from this note, ``broken_prose``
        to nothing. Notes that are not visible from the instance cannot be linked and are left out.
        """
        entry = self.storage.maps.of(instance).files[path]
        note = Note(instance.address, instance.path, path, entry)
        related = {(ref.address or note.address, ref.id) for targets in entry.links.values()
                   for ref in map(parse_ref, targets)}
        unlinked: dict[str, dict[str, Any]] = {}
        broken = []
        for link in self.links(note):
            found = self.find(note, link)
            if isinstance(found, Note):
                if ((found.address, found.entry.id) not in related and found != note
                        and self._visible(instance, found.address)):
                    target = str(Ref(found.entry.id, found.address).seen_from(note.address))
                    unlinked.setdefault(target, {"target": target, "link": link.written, "line": link.line})
            elif found in ("missing", "ambiguous"):
                broken.append({"link": link.written, "line": link.line, "reason": found})
        return {key: value for key, value in (("unlinked_prose", list(unlinked.values())), ("broken_prose", broken))
                if value}

    def _visible(self, instance: Instance, address: str) -> bool:
        owner = self.storage.project.instances.get(address)
        return owner is not None and self.storage.project.visible(instance, owner.extension.id)

    def stale(self, moved: Note, old: str) -> Iterator[tuple[Note, ProseLink]]:
        """Go through prose links that still lead to the path ``moved`` had before."""
        old_path = unicodedata.normalize("NFC", join(moved.folder, old))
        for note in self.notes:
            for link in self.links(note):
                if link.kind == "path":
                    path = target_path(note, link)
                    hit = path is not None and unicodedata.normalize("NFC", path) == old_path
                else:
                    hit = _named(link.target, old) and self.find(note, link) != moved
                if hit:
                    yield note, link


def target_path(note: Note, link: ProseLink) -> str | None:
    """Return the project path a relative link means; ``None`` when it leaves the project."""
    path = posixpath.normpath(posixpath.join(posixpath.dirname(note.project_path), link.target))
    return None if path == ".." or path.startswith("../") else path
