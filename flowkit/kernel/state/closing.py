"""Closed works: moving them to the archive with the editions they relied on, and back."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..io import yaml
from ..io.files import write_text
from ..io.paths import anchored
from ..storage.api import StorageService, Target, parse_ref
from .api import ReopenedWork
from .files import read_state_file
from .parts import Part
from .work_rules import (
    CANCELLED, CLOSED, DONE, FIELDS, OPEN, Works, circle, live_work, ordered, parse_works, works_file,
)

if TYPE_CHECKING:
    from .api import StateService


def read_archive(root: Path, path: Path) -> Works:
    """Return the closed works kept in a file of an archive folder; none when it is absent or empty."""
    # An extension may have dropped fields since, so a closed work may have any.
    return read_state_file(root, path, lambda data: parse_works(data, statuses=CLOSED, extra=None))


def _write_archive(state: StateService, part: Part, works: Works) -> None:
    write_text(*anchored(state.storage.root, state.closed_file(part)), yaml.dump(works_file(works)))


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
    return {"status": "closed", "fields": closed, "file": str(state.closed_file(part))}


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


def reopen(state: StateService, part: Part, name: str) -> ReopenedWork:
    """Move a closed work back with the status ``open``."""
    works, archive = state.read(part), state.closed(part)
    if name in works:
        raise KernelError("invalid_request", f"The work {name} is not closed.", work=name,
                          status=works[name]["status"])
    if name not in archive:
        raise KernelError("unknown_work", f"There is no closed work {name!r}.", work=name, known=list(archive))
    closed = archive.pop(name)
    pinned = [parse_ref(text) for text in closed.get("materials", ())]
    # A live work may have only declared fields; with another one nobody could read the file any more.
    dropped = {key: value for key, value in closed.items()
               if key not in FIELDS and key not in part.declaration.get("fields", {})}
    record = {key: value for key, value in closed.items() if key != "closed" and key not in dropped}
    record.update(status=OPEN, materials=[str(replace(ref, edition=None)) for ref in pinned], updated=state.today)
    works[name] = ordered(record)
    _refuse_circle(part, works, name)
    parent = works.get(closed.get("parent", ""))
    if parent is not None and name in parent.get("done", {}):
        parent["done"] = {child: line for child, line in parent["done"].items() if child != name}
        parent["updated"] = state.today
    # Like closing, keep both copies if we are interrupted between writes, so the work cannot disappear.
    state.write(part, works)
    _write_archive(state, part, archive)
    return ReopenedWork(works[name], state.storage.release(part.instance.address, pinned), dropped)


def _refuse_circle(part: Part, works: Works, name: str) -> None:
    """Refuse to reopen a work that would wait for itself, and say how to take the circle apart.

    While it was closed nobody waited for it, so another work may have got a relation that leads back to it.
    """
    trail = circle(works, name)
    if trail is None:
        return
    target = f"{part.instance.address} {part.name}"
    steps = [(waiting, f"after-={other}") if other in works[waiting].get("after", ()) else (other, "parent=")
             for waiting, other in zip(trail, trail[1:])]
    # The work itself is closed, and only a living one can be changed.
    living = [step for step in steps if step[0] != name]
    if living:
        work, change = next((step for step in living if step[1] != "parent="), living[0])
        advice = f"Take one of these relations out first, for example: flowkit set {target}.{work} {change}"
    else:
        advice = (f"Both relations are in {name} itself. Close {trail[1]}, reopen {name}, run flowkit set {target}."
                  f"{name} after-={trail[1]}, and then reopen {trail[1]}.")
    raise KernelError("work_cycle", f"If {name} were open again, these works would wait for each other: "
                      f"{' → '.join(trail)}. {advice}", works=trail)


def move(state: StateService, part: Part, name: str, other: str, *, after: bool) -> list[str]:
    """Put a work right before or after a sibling and return the new order of the siblings."""
    works, archive = state.read(part), state.closed(part)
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
