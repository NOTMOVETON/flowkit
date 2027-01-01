"""The fields of a work, the form of ``works.yaml``, and when a work may begin."""

from __future__ import annotations

from collections.abc import Callable
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from ..errors import KernelError
from ..fields import boolean, fields, local_name, mapping, sequence
from ..storage.api import parse_ref
from .ops import is_empty

FORMAT = 1
OPEN, ACTIVE, PAUSED, DONE, CANCELLED = "open", "active", "paused", "done", "cancelled"
LIVE = (OPEN, ACTIVE, PAUSED)
CLOSED = (DONE, CANCELLED)
Works = dict[str, dict[str, Any]]


def _text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise KernelError("invalid_value", f"Expected text in {label}. Put text that reads as a number, true, false or "
                          "null in quotes.", field=label)
    return value


def _title(value: Any, label: str) -> str:
    if len(_text(value, label).splitlines()) != 1:
        raise KernelError("invalid_value", f"Write {label} in one line.", field=label)
    return value


def _texts(value: Any, label: str) -> list[str]:
    return [_text(item, label) for item in sequence(value, label)]


def _names(value: Any, label: str) -> list[str]:
    return [local_name(item, label) for item in sequence(value, label)]


def _references(value: Any, label: str) -> list[str]:
    return [str(parse_ref(item)) for item in sequence(value, label)]


def _status(value: Any, label: str) -> str:
    if value not in (*LIVE, *CLOSED):
        raise KernelError("invalid_value", f"{label} must be one of {', '.join((*LIVE, *CLOSED))}.", field=label,
                          allowed=[*LIVE, *CLOSED])
    return value


def _lines(value: Any, label: str) -> dict[str, str]:
    return {local_name(name, label): _text(line, f"{label} {name}") for name, line in mapping(value, label).items()}


# The documented order of fields and the form of each value.
FIELDS: Mapping[str, Callable[[Any, str], Any]] = MappingProxyType({
    "title": _title, "parent": local_name, "after": _names, "status": _status, "urgent": boolean, "skill": _text,
    "question": _text, "open": _texts, "now": _text, "materials": _references, "outcome": _text, "done": _lines,
    "updated": _text, "closed": _text})
LISTS = ("after", "open", "materials")
FILLED = ("done", "updated", "closed")  # by FlowKit


def ordered(record: Mapping[str, Any]) -> dict[str, Any]:
    """Return the fields in the documented order, others last, without empty ones."""
    return {key: record[key] for key in dict.fromkeys((*FIELDS, *record))
            if key in record and not is_empty(record[key]) and not (key == "urgent" and record[key] is False)}


def check_work(record: Any, label: str, *, statuses: Iterable[str], extra: Iterable[str] | None) -> dict[str, Any]:
    """Check one record and return it ordered. ``extra`` names further fields; ``None`` allows any."""
    node = {key: value for key, value in mapping(record, label).items() if value is not None}
    allowed = (*FIELDS, *(node if extra is None else extra))
    fields(node, allowed, label, required=("title", "status"))
    checked = {key: FIELDS[key](value, f"{label} {key}") if key in FIELDS else value for key, value in node.items()}
    if checked["status"] not in tuple(statuses):
        raise KernelError("invalid_value", f"{label} cannot have the status {checked['status']} here.", field=label)
    return ordered(checked)


def parse_works(data: dict[str, Any], *, statuses: Iterable[str], extra: Iterable[str] | None) -> Works:
    """Read the YAML of ``works.yaml``, live or archived."""
    if type(data.get("format")) is not int or data["format"] != FORMAT:
        raise KernelError("invalid_value", f"Works must declare format: {FORMAT}.", field="format")
    fields(data, ("format", "works"), "works")
    return {local_name(name, "work"): check_work(record, f"work {name}", statuses=statuses, extra=extra)
            for name, record in mapping(data.get("works"), "works").items()}


def works_file(works: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Return the YAML of ``works.yaml``. The order of works is kept: it is the soft queue."""
    return {"format": FORMAT, "works": {name: ordered(record) for name, record in works.items()}}


def blockers(works: Works, archive: Works, record: Mapping[str, Any]) -> list[dict[str, str]]:
    """Return the works in ``after`` that are still to be done, with their status. A cancelled one blocks nobody."""
    known = {**archive, **works}
    states = {name: known[name]["status"] if name in known else "unknown" for name in record.get("after", ())}
    return [{"work": name, "status": status} for name, status in states.items() if status not in CLOSED]


def cancelled_prerequisites(works: Works, archive: Works, record: Mapping[str, Any]) -> list[dict[str, str]]:
    """Return the cancelled works in ``after`` with the outcome of each: their result will never come."""
    known = {**archive, **works}
    return [{"work": name, **({"outcome": known[name]["outcome"]} if "outcome" in known[name] else {})}
            for name in record.get("after", ()) if name in known and known[name]["status"] == CANCELLED]


def require_free(works: Works, archive: Works, name: str, record: Mapping[str, Any]) -> None:
    """Refuse to begin a work before everything it depends on is done or cancelled."""
    waiting = blockers(works, archive, record)
    if waiting:
        raise KernelError("blocked", f"{name} has to wait for {', '.join(item['work'] for item in waiting)}.",
                          work=name, by=waiting)


def _waits(works: Mapping[str, Mapping[str, Any]]) -> dict[str, list[str]]:
    waits = {name: [other for other in record.get("after", ()) if other in works] for name, record in works.items()}
    for child, record in works.items():
        parent = record.get("parent")
        if parent in waits:
            waits[parent].append(child)
    return waits


def _trail(waits: dict[str, list[str]], start: str, end: str) -> list[str] | None:
    visited = set()
    todo = [[start]]
    while todo:
        trail = todo.pop()
        for name in waits[trail[-1]]:
            if name == end:
                return [*trail, name]
            if name not in visited:
                visited.add(name)
                todo.append([*trail, name])
    return None


def circle(works: Works, start: str) -> list[str] | None:
    """Find a work that would wait for itself. A work waits for ``after`` and, to close, for its children."""
    return _trail(_waits(works), start, start)


def _live_waits(works: Mapping[str, Mapping[str, Any]]) -> dict[str, list[str]]:
    return _waits({name: record for name, record in works.items() if record["status"] in LIVE})


def check_new_cycles(works: Works, before: Mapping[str, Mapping[str, Any]]) -> None:
    """Refuse a new dependency that closes a cycle, leaving earlier cycles visible and repairable."""
    waits, previous = _live_waits(works), _live_waits(before)
    for name, dependencies in waits.items():
        for other in dict.fromkeys(dependencies):
            if other in previous.get(name, ()):
                continue
            trail = [name] if other == name else _trail(waits, other, name)
            if trail:
                cycle = [name, *trail]
                raise KernelError("work_cycle", f"These works would wait for each other: {' → '.join(cycle)}. "
                                  "Remove one of these relations and retry.", works=cycle)


def live_work(works: Works, archive: Works, name: str) -> dict[str, Any]:
    """Return a live work or say why there is none."""
    if name in works:
        return works[name]
    if name in archive:
        raise closed_error(archive, name)
    raise KernelError("unknown_work", f"There is no work {name!r}.", work=name, known=list(works))


def closed_error(archive: Works, name: str) -> KernelError:
    """Build the error for a name that belongs to a closed work."""
    record = archive[name]
    return KernelError("work_closed", f"The work {name} is closed: {record['status']} on {record.get('closed')}. "
                       "Reopen it, or use another name for new work.", work=name, status=record["status"],
                       outcome=record.get("outcome"))


def begin(works: Works, archive: Works, name: str, skill: str) -> dict[str, Any]:
    """Return a work as it is once a skill was opened for it: an open one becomes active."""
    record = {**live_work(works, archive, name), "skill": skill}
    # An explicit set is needed to resume a paused work; opening its skill can be a review.
    if record["status"] == OPEN:
        require_free(works, archive, name, record)
        record["status"] = ACTIVE
    return ordered(record)
