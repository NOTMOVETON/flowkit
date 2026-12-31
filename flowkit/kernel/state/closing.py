"""Closed works: moving them to the archive with the editions they relied on, and back."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..io import yaml
from ..io.files import read_yaml, write_text
from ..io.paths import anchored
from ..storage.api import StorageService, Target, parse_ref
from .parts import Part
from .work_rules import CANCELLED, CLOSED, DONE, OPEN, Works, live_work, ordered, parse_works, works_file

if TYPE_CHECKING:
    from .api import StateService

ARCHIVE_FILE = "works.yaml"


def read_archive(root: Path, place: Path) -> Works:
    """Return the closed works kept in the archive folder ``place``."""
    path = place / ARCHIVE_FILE
    try:
        # An extension may have dropped fields since, so a closed work may have any.
        return parse_works(read_yaml(*anchored(root, path)), statuses=CLOSED, extra=None)
    except KernelError as exc:
        if exc.code == "missing_file":
            return {}
        raise KernelError("invalid_state", f"{path}: {exc.message}", path=str(path), reason=exc.as_dict()) from exc


def _write_archive(state: StateService, part: Part, works: Works) -> None:
    target = part.instance.places["archive"] / ARCHIVE_FILE
    write_text(*anchored(state.storage.root, target), yaml.dump(works_file(works)))


def children(works: Works, name: str) -> list[str]:
    """Return the living works right below a work."""
    return [child for child, record in works.items() if record.get("parent") == name]


def close(state: StateService, part: Part, works: Works, archive: Works, name: str) -> dict[str, Any]:
    """Move a work that is done or cancelled from the live works to the archive."""
    record = works[name]
    if record["status"] == DONE and "outcome" not in record:
        raise KernelError("outcome_required", f"Say in outcome what came out of {name} to mark it done.", work=name)
    living = children(works, name)
    if living:
        raise KernelError("open_children", f"Close these works below {name} first: {', '.join(living)}.", work=name,
                          children=living)
    materials = _pin(state, part, name, record)
    closed = ordered({**record, "materials": materials, "closed": state.today})
    left = {key: value for key, value in works.items() if key != name}
    parent = record.get("parent")
    if parent in left:
        trace = {**left[parent].get("done", {}), name: _trace(record)}
        left[parent] = ordered({**left[parent], "done": trace, "updated": state.today})
    # The archive first: an interruption then leaves the work twice, never nowhere.
    _write_archive(state, part, {**archive, name: closed})
    state.write(part, left)
    return {"status": "closed", "fields": closed, "file": str(part.instance.places["archive"] / ARCHIVE_FILE)}


def _pin(state: StateService, part: Part, name: str, record: dict[str, Any]) -> list[str]:
    """Pin the materials of a work to their current editions; all must be available before any is kept."""
    storage, instance = state.storage, part.instance
    current = [_material(storage, part, name, text) for text in record.get("materials", ())]
    pinned = [storage.resolve(instance, replace(item.ref, edition=item.entry.edition)) for item in current]
    for item in pinned:
        storage.pin(item)
    return [str(item.ref) for item in pinned]


def _material(storage: StorageService, part: Part, name: str, text: str) -> Target:
    try:
        return storage.resolve(part.instance, parse_ref(text))
    except KernelError as exc:
        raise KernelError(exc.code, f"The material {text} of {part.name}.{name} cannot be found: {exc.message} To "
                          f"close the work without it, add materials-={text} to the same command.", **exc.details,
                          work=name, material=text) from exc


def _trace(record: dict[str, Any]) -> str:
    outcome = " ".join(record.get("outcome", "").split())
    if record["status"] == CANCELLED:
        return f"{CANCELLED}: {outcome}" if outcome else CANCELLED
    return outcome


def reopen(state: StateService, part: Part, name: str) -> tuple[dict[str, Any], list[str]]:
    """Move a closed work back with the status ``open``. Return it and the editions no longer kept."""
    works, archive = state.read(part), read_archive(state.storage.root, part.instance.places["archive"])
    if name in works:
        raise KernelError("invalid_request", f"The work {name} is not closed.", work=name,
                          status=works[name]["status"])
    if name not in archive:
        raise KernelError("unknown_work", f"There is no closed work {name!r}.", work=name, known=list(archive))
    closed = archive.pop(name)
    pinned = [parse_ref(text) for text in closed.get("materials", ())]
    record = {key: value for key, value in closed.items() if key != "closed"}
    record.update(status=OPEN, materials=[str(replace(ref, edition=None)) for ref in pinned], updated=state.today)
    works[name] = ordered(record)
    parent = works.get(closed.get("parent", ""))
    if parent is not None and name in parent.get("done", {}):
        parent["done"] = {child: line for child, line in parent["done"].items() if child != name}
        parent["updated"] = state.today
    state.write(part, works)
    _write_archive(state, part, archive)
    return works[name], state.storage.release(part.instance.address, pinned)


def move(state: StateService, part: Part, name: str, other: str, *, after: bool) -> list[str]:
    """Put a work right before or after a sibling and return the new order of the siblings."""
    works, archive = state.read(part), read_archive(state.storage.root, part.instance.places["archive"])
    record, target = live_work(works, archive, name), live_work(works, archive, other)
    parent = record.get("parent")
    if name == other or target.get("parent") != parent:
        raise KernelError("invalid_request", f"{name} and {other} must be different works with the same parent: the "
                          "order matters only among siblings.", work=name, other=other)
    names = [item for item in works if item != name]
    names.insert(names.index(other) + after, name)
    record["updated"] = state.today
    state.write(part, {item: works[item] for item in names})
    return [item for item in names if works[item].get("parent") == parent]
