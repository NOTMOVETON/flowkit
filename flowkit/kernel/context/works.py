"""The works that entries list, and the work a skill is opened for."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Iterator, Sequence

from ..errors import KernelError
from ..project.tree import Instance
from ..state.api import Kind, Listed, Part, SessionMemory, StateService, parts_of
from .document import fenced_value, one_line
from .providers import Scope, Section

if TYPE_CHECKING:
    from ..api import Kernel

MAX_LISTED = 20
_ELSEWHERE = "also open in another session"


def require_work(state: StateService, instance: Instance, name: str) -> None:
    """Require a live work of the instance."""
    state.live_work(state.works_part(instance, name), name)


def works_sections(kernel: Kernel, session: str, scope: Scope) -> Iterator[Section]:
    """Provide the works of an entry, or the complete record for ``open <skill> --work``."""
    memory = scope.state.memory(session)
    if scope.kind == "project":
        if scope.requested:
            yield from _project(memory, scope)
    elif scope.instance is not None:
        if scope.skill is None:
            yield from _instance(scope.state, memory, scope.instance)
        elif scope.work is not None:
            yield from _record(scope.state, memory, scope.instance, scope.work, scope.skill.name)


def _listed(state: StateService, instance: Instance) -> Iterator[tuple[Part, Kind]]:
    """Go through the parts whose records entries list."""
    for part in parts_of(instance).values():
        if state.kinds[part.kind].listed:
            yield part, state.kinds[part.kind]


def _project(memory: SessionMemory, scope: Scope) -> Iterator[Section]:
    elsewhere = memory.elsewhere()
    found, unreadable = [], []
    for instance in scope.project.instances.values():
        for part, kind in _listed(scope.state, instance):
            try:
                items = kind.overview(scope.state.read(part))
            except KernelError as exc:
                unreadable.append(f"- `{instance.address}` — not available: {one_line(exc.message)}")
                continue
            found += [(part, item) for item in items if item.active]
    found.sort(key=lambda pair: not pair[1].record.get("urgent", False))
    shown = found[:MAX_LISTED]
    lines = [f"- `{part.instance.address}` · {_line(part, item, elsewhere)}" for part, item in shown]
    if len(found) > len(shown):
        lines.append(f"- {len(found) - len(shown)} more; `state <instance>` shows them")
    if lines or unreadable:
        yield Section("active", "## Active works\n\n" + "\n".join([*lines, *unreadable]),
                      partial(_remember, memory, shown))


def _instance(state: StateService, memory: SessionMemory, instance: Instance) -> Iterator[Section]:
    for part, kind in _listed(state, instance):
        heading = f"## {part.name.capitalize()}"
        try:
            items = kind.overview(state.read(part))
        except KernelError as exc:
            yield Section(part.name, f"{heading}\n\nNot available: {exc.message}")
            continue
        if not items:
            continue
        elsewhere = memory.elsewhere()
        shown = items[:MAX_LISTED]
        lines = [f"{'  ' * item.depth}- {_line(part, item, elsewhere, status=True)}" for item in shown]
        more = f"\n- {len(items) - len(shown)} more" if len(items) > len(shown) else ""
        yield Section(part.name, f"{heading}\n\nIn the order of the queue; `state {instance.address} "
                      f"{part.name}.<name>` shows one completely.\n\n" + "\n".join(lines) + more,
                      partial(_remember, memory, [(part, item) for item in shown]))


def _line(part: Part, item: Listed, elsewhere: set[tuple[str, str, str]], *, status: bool = False) -> str:
    record = item.record
    marks = [record["status"]] if status and "status" in record else []
    marks += ["urgent"] if record.get("urgent") else []
    text = f"`{item.name}`{' [' + ', '.join(marks) + ']' if marks else ''}"
    if "title" in record:
        text += f" — {one_line(record['title'])}"
    if "now" in record:
        text += f" — now: {one_line(record['now'])}"
    if status and "after" in record:
        text += f" — after {', '.join(record['after'])}"
    return text + (f" — {_ELSEWHERE}" if (part.instance.path, part.name, item.name) in elsewhere else "")


def _remember(memory: SessionMemory, listed: Sequence[tuple[Part, Listed]]) -> None:
    """Note the fields that a list gave completely."""
    for part, item in listed:
        record = item.record
        memory.show(part, {(item.name, key): record[key] for key in ("title", "now", "status")
                           if key in record and one_line(record[key]) == record[key]})


def _record(state: StateService, memory: SessionMemory, instance: Instance, name: str,
            skill: str) -> Iterator[Section]:
    """Show the work as it is once the skill is open; the state command area writes that change."""
    part = state.works_part(instance, name)
    begun = state.begun(part, name, skill)
    note = f"\n\nThis work is {_ELSEWHERE}." if (instance.path, part.name, name) in memory.elsewhere() else ""
    if begun.cancelled:
        reasons = "; ".join(f"`{item['work']}`" + (f" ({one_line(item['outcome'])})" if "outcome" in item else "")
                            for item in begun.cancelled)
        note += f"\n\nIt came after works that were cancelled: {reasons}. Check that it still makes sense."
    yield Section("record", f"## Work `{name}`\n\n{fenced_value(begun.record)}{note}\n\n"
                  f"Keep it current while you work: `set {instance.address} {part.name}.{name} <field>=<value>`.",
                  partial(memory.show, part, {(name,): begun.record}))
