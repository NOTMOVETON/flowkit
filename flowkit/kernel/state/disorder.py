"""Find state files that cannot be read and works whose ``parent`` or ``after`` make no sense."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..project.tree import Instance
from .parts import parts_of
from .work_rules import circle

if TYPE_CHECKING:
    from .api import StateService


def damaged_files(state: StateService, instance: Instance) -> list[dict[str, str]]:
    """List the state and archive files of an instance that cannot be read, each with the reason.

    Files of parts that are switched off count too: other commands have to read them.
    """
    found = []
    for part in parts_of(instance, disabled=True).values():
        readers = [state.read, state.closed] if state.kinds[part.kind].closes else [state.read]
        for read in readers:
            try:
                read(part)
            except KernelError as exc:
                reason = exc.details.get("reason", {"code": exc.code})
                found.append({"part": part.name, "code": reason["code"], "message": exc.message})
    return found


def disorder(state: StateService, instance: Instance) -> dict[str, list[dict[str, Any]]]:
    """List by kind what is wrong with the state of an instance; kinds without findings are empty."""
    unknown: list[dict[str, Any]] = []
    circles: list[dict[str, Any]] = []
    for part in state.works_parts(instance):
        try:
            works, archive = state.read(part), state.closed(part)
        except KernelError:
            continue  # It is among the damaged files.
        looked_at: set[str] = set()
        for name, record in works.items():
            for field, wanted in (("parent", [record["parent"]] if "parent" in record else []),
                                  ("after", record.get("after", ()))):
                unknown += [{"work": f"{part.name}.{name}", field: other} for other in wanted
                            if other not in works and other not in archive]
            trail = None if name in looked_at else circle(works, name)
            if trail:
                looked_at.update(trail)
                circles.append({"part": part.name, "works": trail})
    return {"damaged_state": damaged_files(state, instance), "unknown_works": unknown, "work_circles": circles}
