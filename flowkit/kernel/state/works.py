"""Parts of the kind ``works``: what ``set`` may do to a work."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any, Mapping

from ..errors import KernelError
from ..extensions.state_parts import PartForm
from ..fields import local_name
from ..io import yaml
from ..storage.api import parse_ref
from .closing import close
from .merge import Merge, MergeForm, larger
from .ops import Op, same
from .parts import Kind, Listed, Part, Update
from .work_rules import (
    ACTIVE, CLOSED, DONE, FIELDS, FILLED, FORMAT, LISTS, LIVE, OPEN, Works, cancelled_prerequisites, check_new_cycles,
    check_work, circle, closed_error, live_work, parse_works, require_free, works_file,
)

if TYPE_CHECKING:
    from .api import StateService


def _extra(part: Part) -> dict[str, str]:
    return part.declaration.get("fields", {})


def _load_file(data: dict[str, Any]) -> dict[str, Any]:
    """Read a file of live or closed works for a merge, whatever fields an extension has added."""
    return works_file(parse_works(data, statuses=(*LIVE, *CLOSED), extra=None)) if data else {}


def _render_file(merged: dict[str, Any], ours: dict[str, Any], merge: Merge) -> str:
    works = merged.get("works", {})
    check_new_cycles(works, ours.get("works", {}))
    return yaml.dump(works_file(works))


class WorksKind(Kind):
    """Works with nesting and dependencies. Closed ones move to the archive of the instance."""

    form = PartForm(described=True, include="core.works", file="works.yaml")
    record = "work"
    references = ("materials",)
    closes = True
    merging = MergeForm(rules={"updated": larger, "closed": larger}, depths={"works": 2}, load=_load_file,
                        render=_render_file, recognizes=lambda data: "format" in data and "works" in data)
    listed = True

    def load(self, part: Part, data: dict[str, Any]) -> Works:
        """Read live works strictly, because the rules below rely on their form."""
        return parse_works(data, statuses=LIVE, extra=_extra(part))

    def dump(self, part: Part, content: Works) -> dict[str, Any]:
        """Add the format and order the fields."""
        return works_file(content)

    def validate(self, part: Part, content: dict[str, Any]) -> Works:
        """Check complete works. An operation cannot close one by replacing them."""
        return parse_works({"format": FORMAT, "works": content}, statuses=LIVE, extra=_extra(part))

    def prepare(self, part: Part, op: Op) -> Op:
        """Check the field and the form of its value."""
        name = op.field
        if name in FILLED:
            raise KernelError("system_input", f"FlowKit fills {name}; do not set it.", fields=[name])
        if name not in FIELDS:
            if name not in _extra(part):
                raise KernelError("invalid_fields", f"A work has no field {name!r}.", field=name,
                                  known=[key for key in (*FIELDS, *_extra(part)) if key not in FILLED])
            return op
        if op.action != "set" and name not in LISTS:
            raise KernelError("invalid_value", f"{name} is not a list. Use {name}=<value>.", field=name)
        if op.value is None:
            return op
        value = FIELDS[name](op.value if op.action == "set" else [op.value], name)
        if name == "materials":
            value = [_unpinned(text, part) for text in value]
        if name in LISTS:
            value = list(dict.fromkeys(value))
        return replace(op, value=value if op.action == "set" else value[0])

    def commit(self, state: StateService, part: Part, update: Update) -> dict[str, Any]:
        """Apply the rules of works, then write the work or move it to the archive."""
        works, archive = state.read(part), state.closed(part)
        name = str(update.record)
        before = update.before or {}
        if update.before is None:
            local_name(name, "work")
            if name in archive:
                raise closed_error(archive, name)
            if "title" not in update.after:
                raise KernelError("invalid_fields", f"There is no work {name!r} yet. A new one needs a title.",
                                  field=name, missing=["title"], known=list(works))
        record = check_work({"status": OPEN, **update.after}, f"work {name}", statuses=(*LIVE, *CLOSED),
                            extra=_extra(part))
        changed = {**works, name: record}
        if update.touched & {"parent", "after"}:
            check_relations(changed, archive, name, before)
        for text in record.get("materials", ()):
            if text not in before.get("materials", ()):
                state.storage.resolve(part.instance, parse_ref(text))
        status, previous = record["status"], before.get("status", OPEN)
        report: dict[str, Any] = {}
        if status != previous and (status == ACTIVE or (status == DONE and previous == OPEN)):
            require_free(changed, archive, name, record)
            dropped = cancelled_prerequisites(changed, archive, record)
            report = {"cancelled_prerequisites": dropped} if dropped else {}
        record["updated"] = state.today
        if status in CLOSED:
            return {**close(state, part, changed, archive, name), **report}
        state.write(part, changed)
        return report

    def overview(self, content: Works) -> list[Listed]:
        """List children after their parent and siblings in their order.

        If the file already has a cycle of parents, begin with the first work in it.
        """
        children: dict[str | None, list[str]] = {}
        for name, record in content.items():
            parent = record.get("parent")
            children.setdefault(parent if parent in content else None, []).append(name)
        result: dict[str, Listed] = {}
        for start in (*children.get(None, []), *content):
            todo = [(start, 0)]
            while todo:
                name, depth = todo.pop()
                if name not in result:
                    result[name] = Listed(name, content[name], depth, active=content[name]["status"] == ACTIVE)
                    todo += [(child, depth + 1) for child in reversed(children.get(name, []))]
        return list(result.values())


def _unpinned(text: str, part: Part) -> str:
    ref = parse_ref(text).seen_from(part.instance.address)
    if ref.edition:
        raise KernelError("invalid_value", f"Leave the edition out of {text}: a live work follows the current one, and "
                          "FlowKit records the editions when it closes.", field="materials", reference=text)
    return str(ref)


def check_replaced(state: StateService, part: Part, works: Works, before: Mapping[str, Any]) -> None:
    """Refuse complete works in which a new name belongs to a closed work or a new relation makes no sense."""
    changed = [name for name, record in works.items() if name not in before or any(
        not same(record.get(field), before[name].get(field)) for field in ("parent", "after"))]
    archive = state.closed(part) if changed else {}
    for name in changed:
        if name not in before and name in archive:
            raise closed_error(archive, name)
        check_relations(works, archive, name, before.get(name, {}))


def check_relations(works: Works, archive: Works, name: str, before: Mapping[str, Any]) -> None:
    """Refuse a new ``parent`` or ``after`` of a work that leads nowhere, or that makes a work wait for itself."""
    record = works[name]
    parent = record.get("parent")
    if parent is not None and not same(parent, before.get("parent")):
        live_work(works, archive, parent)
    for item in record.get("after", ()):
        if item not in works and item not in archive and item not in before.get("after", ()):
            raise KernelError("unknown_work", f"There is no work {item!r} to wait for.", work=item, known=list(works))
    cycle = circle(works, name)
    if cycle:
        raise KernelError("work_cycle", f"These works would wait for each other: {' → '.join(cycle)}.", works=cycle)
