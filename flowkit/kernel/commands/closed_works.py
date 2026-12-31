"""The closed works of all instances as documents for search. They are searched only when asked for."""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Callable, Mapping

from ..errors import KernelError
from ..project.tree import Instance
from ..search.api import Document, Key
from ..state.api import StateService, parts_of
from ..storage.api import StorageService

WORKS = "works"
_TYPE = "work"


class ClosedWorks:
    """Records of ``<archive>/works.yaml``. A document has the name that ``state`` shows the work by."""

    name = WORKS
    archive = True

    def __init__(self, open_state: Callable[[StorageService], StateService]) -> None:
        self._open_state = open_state

    def listing(self, storage: StorageService) -> Mapping[str, Mapping[str, str]]:
        """Read the archives. One that is damaged now is left out."""
        state, result = self._open_state(storage), {}
        for address, instance in storage.project.instances.items():
            try:
                records = state.closed(instance)
            except KernelError:
                continue
            place = _path(state, instance)
            result[address] = {f"{_part(instance)}.{name}": _version(place, record)
                               for name, record in records.items()}
        return result

    def load(self, storage: StorageService, address: str, document_id: str) -> Document | None:
        """Turn one record into text."""
        state, instance = self._open_state(storage), storage.project.instances[address]
        record = state.closed(instance).get(document_id.partition(".")[2])
        if record is None:
            return None
        place = _path(state, instance)
        folder = os.path.relpath(instance.places["archive"], instance.folder)
        return Document(Key(WORKS, address, document_id), place, _TYPE, folder, record["title"], _text(record),
                        _version(place, record), about=record.get("question"))


def _part(instance: Instance) -> str:
    """Return the name of the state part whose closed works the archive holds."""
    return next((part.name for part in parts_of(instance, disabled=True).values() if part.kind == "works"), WORKS)


def _path(state: StateService, instance: Instance) -> str:
    return os.path.relpath(state.closed_file(instance), state.storage.root)


def _version(place: str, record: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps([place, record], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _text(record: Mapping[str, Any]) -> str:
    """Join what a person would look for: the title, the question, the outcome and what was left or done."""
    lines = [record["title"], *(record[key] for key in ("question", "outcome", "now") if key in record),
             *(f"- {line}" for line in record.get("open", ())),
             *(f"- {name}: {line}" for name, line in record.get("done", {}).items())]
    return "\n\n".join(lines) + "\n"
