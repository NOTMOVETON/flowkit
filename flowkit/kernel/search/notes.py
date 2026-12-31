"""The registered notes of all instances as documents."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Callable, Mapping

from ..errors import KernelError
from ..io.content import digest_of
from ..io.files import read_bytes
from ..io.paths import join
from ..project.tree import Instance
from ..storage.api import Entry, StorageService
from .api import Document, Key
from .markdown import SUFFIXES, first_heading

NOTES = "notes"
# Larger files are data rather than notes. A long book of notes in Russian passes one megabyte.
_MAX_BYTES = 4 * 1024 * 1024


class NotesSource:
    """Notes from the maps. The registered text is indexed, not an edit nobody has registered yet."""

    name = NOTES
    archive = False

    def listing(self, storage: StorageService) -> Mapping[str, Mapping[str, str]]:
        """Read versions from the maps alone."""
        maps, errors = storage.maps.all(), storage.maps.errors
        return {address: {entry.id: _version(path, entry) for path, entry in maps[address].files.items()}
                for address in storage.project.instances if address in maps and address not in errors}

    def load(self, storage: StorageService, address: str, document_id: str) -> Document | None:
        """Read the text of a note."""
        content = storage.maps.all()[address]
        path = content.paths[document_id]
        return note_document(storage.root, storage.project.instances[address], path, content.files[path],
                             registered=storage.copy_of)


def note_document(root: Path, instance: Instance, path: str, entry: Entry, *,
                  registered: Callable[[Instance, Entry], bytes | None] = lambda *_: None) -> Document | None:
    """Describe a note for the index; ``None`` when its text is gone.

    If the file was edited without registration, ``registered`` may give the text the map means.
    Otherwise the edited text has to do, under a version that makes the next search look again.
    """
    version = _version(path, entry)
    data: bytes | None = None
    try:
        data = read_bytes(root, join(instance.path, path), max_bytes=_MAX_BYTES)
    except KernelError as exc:
        if exc.code == "file_too_large":
            return _document(instance, path, entry, version, None)
    if data is None or digest_of(data) != entry.digest:
        copy = registered(instance, entry)
        if copy is not None:
            data = copy
        elif data is None:
            return None
        else:
            version = f"{version}/{digest_of(data)}"
    return _document(instance, path, entry, version, _text(data))


def _document(instance: Instance, path: str, entry: Entry, version: str, text: str | None) -> Document:
    heading = first_heading(text) if text and path.lower().endswith(SUFFIXES) else None
    name = PurePosixPath(path)
    return Document(Key(NOTES, instance.address, entry.id), join(instance.path, path), entry.type,
                    name.parent.as_posix(), heading or entry.about or name.stem, text, version, entry.edition,
                    entry.about)


def _version(path: str, entry: Entry) -> str:
    known = json.dumps([path, entry.type, entry.about, entry.edition, entry.digest, _MAX_BYTES], ensure_ascii=False)
    return hashlib.sha256(known.encode("utf-8")).hexdigest()


def _text(data: bytes) -> str | None:
    """Decode plain text of a reasonable size."""
    if len(data) > _MAX_BYTES or b"\0" in data:
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeError:
        return None
