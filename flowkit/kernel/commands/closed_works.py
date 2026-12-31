"""The closed works of all instances as documents for search. They are searched only when asked for."""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Callable, Mapping

from ..errors import KernelError
from ..search.api import Document, Key
from ..state.api import Part, StateService
from ..storage.api import StorageService

WORKS = "works"
_TYPE = "work"


class ClosedWorks:
    """Closed works in the archives of instances. A document has the name that ``state`` shows the work by."""

    name = WORKS
    archive = True

    def __init__(self, open_state: Callable[[StorageService], StateService]) -> None:
        self._open_state = open_state

    def listing(self, storage: StorageService) -> Mapping[str, Mapping[str, str]]:
        """Read the archives. One that is damaged now is left out."""
        state, result = self._open_state(storage), {}
        for address, instance in storage.project.instances.items():
            result[address] = {}
            for part in state.works_parts(instance, disabled=True):
                try:
                    records = state.closed(part)
                except KernelError:
                    continue
                place = _path(state, part)
                result[address] |= {f"{part.name}.{name}": _version(place, record) for name, record in records.items()}
        return result

    def load(self, storage: StorageService, address: str, document_id: str) -> Document | None:
        """Turn one record into text."""
        state, instance = self._open_state(storage), storage.project.instances[address]
        name, _, work = document_id.partition(".")
        part = next((part for part in state.works_parts(instance, disabled=True) if part.name == name), None)
        record = state.closed(part).get(work) if part is not None else None
        if part is None or record is None:
            return None
        place = _path(state, part)
        folder = os.path.relpath(instance.places["archive"], instance.folder)
        return Document(Key(WORKS, address, document_id), place, _TYPE, folder, record["title"], _text(record),
                        _version(place, record), about=record.get("question"))


def _path(state: StateService, part: Part) -> str:
    return os.path.relpath(state.closed_file(part), state.storage.root)


def _version(place: str, record: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps([place, record], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _text(record: Mapping[str, Any]) -> str:
    """Join what a person would look for: the title, the question, the outcome and what was left or done."""
    lines = [record["title"], *(record[key] for key in ("question", "outcome", "now") if key in record),
             *(f"- {line}" for line in record.get("open", ())),
             *(f"- {name}: {line}" for name, line in record.get("done", {}).items())]
    return "\n\n".join(lines) + "\n"
