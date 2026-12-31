"""Copies of the last registered text of each note, kept in the machine-local cache.

A copy is trusted only when its digest equals the one in the map: the map may have come from
another machine, or the address may have belonged to another instance.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from ..io.content import Content, digest_of, read_content, remove_file
from ..io.files import write_bytes
from .digests import Digests
from .map import Entry

SHADOW = ".flowkit/shadow"


class Shadows:
    """The shadow copies of one project."""

    def __init__(self, root: Path, digests: Digests) -> None:
        self.root = root
        self._digests = digests

    @staticmethod
    def _path(address: str, note_id: str) -> str:
        return f"{SHADOW}/{address}/{note_id}"

    def read(self, address: str, entry: Entry) -> bytes | None:
        """Return the registered text of a note, or ``None`` when there is no exact copy."""
        found = read_content(self.root, self._path(address, entry.id))
        return found.data if found is not None and found.digest == entry.digest else None

    def file(self, address: str, note_id: str) -> Path:
        """Return where the copy of a note lies, if there is one."""
        return self.root / self._path(address, note_id)

    def store(self, address: str, note_id: str, content: Content) -> None:
        """Remember the text that was just registered."""
        if content.data is None:
            self.remove(address, note_id)
        else:
            write_bytes(self.root, self._path(address, note_id), content.data, durable=False)

    def refresh(self, address: str, entry: Entry, path: str) -> None:
        """Make a copy of an unchanged note if there is none, for example after ``git clone``.

        ``path`` is the file of the note, relative to the project.
        """
        if self._digests.of(self._path(address, entry.id)) == entry.digest:
            return
        content = read_content(self.root, path)
        if content is not None and content.digest == entry.digest and content.data is not None:
            self.store(address, entry.id, content)

    def rename(self, address: str, entry: Entry, new_id: str) -> None:
        """Keep the copy when a note gets another id."""
        data = self.read(address, entry)
        if data is not None:
            self.store(address, new_id, Content(digest_of(data), data))
        self.remove(address, entry.id)

    def readdress(self, old: str, new: str, entries: Iterable[Entry]) -> int:
        """Move the copies of these notes after their instance got another address. Return how many moved."""
        moved = 0
        for entry in entries:
            data = self.read(old, entry)
            if data is None:
                continue
            if self.read(new, entry) is None:
                self.store(new, entry.id, Content(entry.digest, data))
                moved += 1
            self.remove(old, entry.id)
        return moved

    def remove(self, address: str, note_id: str) -> None:
        """Forget the copy of a note."""
        remove_file(self.root, self._path(address, note_id))
