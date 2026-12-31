"""The closed works of all instances as documents. They are searched only when asked for."""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Mapping

from ..errors import KernelError
from ..project.tree import Instance
from ..state.closing import ARCHIVE_FILE, read_archive
from ..state.parts import parts_of
from ..storage.service import Storage
from .api import Document, Key

WORKS = "works"
_TYPE = "work"


class ClosedWorks:
    """Records of ``<archive>/works.yaml``. A document has the name that ``state`` shows the work by."""

    name = WORKS
    archive = True

    def listing(self, storage: Storage) -> Mapping[str, Mapping[str, str]]:
        """Read the archives. One that is damaged now is left out."""
        result = {}
        for address, instance in storage.project.instances.items():
            try:
                records = read_archive(storage.root, instance.places["archive"])
            except KernelError:
                continue
            place = _path(storage, instance)
            result[address] = {f"{_part(instance)}.{name}": _version(place, record)
                               for name, record in records.items()}
        return result

    def load(self, storage: Storage, address: str, document_id: str) -> Document | None:
        """Turn one record into text."""
        instance = storage.project.instances[address]
        record = read_archive(storage.root, instance.places["archive"]).get(document_id.partition(".")[2])
        if record is None:
            return None
        place = _path(storage, instance)
        folder = os.path.relpath(instance.places["archive"], instance.folder)
        return Document(Key(WORKS, address, document_id), place, _TYPE, folder, record["title"], _text(record),
                        _version(place, record), about=record.get("question"))


def _part(instance: Instance) -> str:
    """Return the name of the state part whose closed works the archive holds."""
    return next((part.name for part in parts_of(instance, disabled=True).values() if part.kind == "works"), WORKS)


def _path(storage: Storage, instance: Instance) -> str:
    return os.path.relpath(instance.places["archive"] / ARCHIVE_FILE, storage.root)


def _version(place: str, record: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps([place, record], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _text(record: Mapping[str, Any]) -> str:
    """Join what a person would look for: the title, the question, the outcome and what was left or done."""
    lines = [record["title"], *(record[key] for key in ("question", "outcome", "now") if key in record),
             *(f"- {line}" for line in record.get("open", ())),
             *(f"- {name}: {line}" for name, line in record.get("done", {}).items())]
    return "\n\n".join(lines) + "\n"
