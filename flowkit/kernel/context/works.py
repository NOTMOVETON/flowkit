"""The works that entries list, and the work a skill is opened for."""

from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator, Sequence

from ..errors import KernelError
from ..project.tree import Instance
from ..state.closing import read_archive
from ..state.kinds import read_part
from ..state.memory import Memory
from ..state.parts import Part, part_of, parts_of
from ..state.work_rules import ACTIVE, OPEN, Works, begin, cancelled_prerequisites, live_work
from .document import fenced_value, one_line
from .providers import Scope, Section

if TYPE_CHECKING:
    from ..api import Kernel

MAX_LISTED = 20
_ELSEWHERE = "also open in another session"


def works_part(instance: Instance) -> Part:
    """Return the part with the works of an instance."""
    declared = parts_of(instance, disabled=True).values()
    name = next((part.name for part in declared if part.kind == "works"), None)
    if name is None:
        raise KernelError("unknown_part", f"{instance.extension.id} keeps no works.", address=instance.address)
    return part_of(instance, name)


def require_work(root: Path, instance: Instance, name: str) -> None:
    """Require a live work of the instance."""
    live_work(read_part(root, works_part(instance)), read_archive(root, instance.places["archive"]), name)


def works_sections(kernel: Kernel, session: str, scope: Scope) -> Iterator[Section]:
    """Provide the works of an entry, or the complete record for ``open <skill> --work``."""
    memory = Memory(kernel.database, session)
    if scope.kind == "project":
        if scope.requested:
            yield from _project(kernel, memory, scope)
    elif scope.instance is not None:
        if scope.skill is None:
            yield from _instance(kernel, memory, scope.instance)
        elif scope.work is not None:
            yield from _record(kernel, memory, scope.instance, scope.work, scope.skill.name)


def _parts(instance: Instance) -> list[Part]:
    return [part for part in parts_of(instance).values() if part.kind == "works"]


def _project(kernel: Kernel, memory: Memory, scope: Scope) -> Iterator[Section]:
    elsewhere = memory.elsewhere()
    found, unreadable = [], []
    for instance in scope.project.instances.values():
        for part in _parts(instance):
            try:
                works = read_part(kernel.root, part)
            except KernelError as exc:
                unreadable.append(f"- `{instance.address}` — not available: {one_line(exc.message)}")
                continue
            found += [(part, name, record) for name, record in works.items() if record["status"] == ACTIVE]
    found.sort(key=lambda item: not item[2].get("urgent", False))
    shown = found[:MAX_LISTED]
    lines = [f"- `{part.instance.address}` · {_line(part, name, record, elsewhere)}" for part, name, record in shown]
    if len(found) > len(shown):
        lines.append(f"- {len(found) - len(shown)} more; `state <instance>` shows them")
    if lines or unreadable:
        yield Section("active", "## Active works\n\n" + "\n".join([*lines, *unreadable]),
                      partial(_remember, memory, shown))


def _instance(kernel: Kernel, memory: Memory, instance: Instance) -> Iterator[Section]:
    for part in _parts(instance):
        try:
            works = read_part(kernel.root, part)
        except KernelError as exc:
            yield Section(part.name, f"## Works\n\nNot available: {exc.message}")
            continue
        if not works:
            continue
        elsewhere = memory.elsewhere()
        shown = list(_tree(works))[:MAX_LISTED]
        lines = [f"{'  ' * depth}- {_line(part, name, works[name], elsewhere, status=True)}" for name, depth in shown]
        more = f"\n- {len(works) - len(shown)} more" if len(works) > len(shown) else ""
        yield Section(part.name, f"## Works\n\nIn the order of the queue; `state {instance.address} "
                      f"{part.name}.<name>` shows one completely.\n\n" + "\n".join(lines) + more,
                      partial(_remember, memory, [(part, name, works[name]) for name, _ in shown]))


def _tree(works: Works) -> Iterator[tuple[str, int]]:
    """Go through works with their depth: children follow their parent, siblings keep their order."""
    children: dict[str | None, list[str]] = {}
    for name, record in works.items():
        parent = record.get("parent")
        children.setdefault(parent if parent in works else None, []).append(name)
    todo = [(name, 0) for name in reversed(children.get(None, []))]
    while todo:
        name, depth = todo.pop()
        yield name, depth
        todo += [(child, depth + 1) for child in reversed(children.get(name, []))]


def _line(part: Part, name: str, record: dict[str, Any], elsewhere: set[tuple[str, str]], *,
          status: bool = False) -> str:
    marks = [record["status"]] if status else []
    marks += ["urgent"] if record.get("urgent") else []
    text = f"`{name}`{' [' + ', '.join(marks) + ']' if marks else ''} — {one_line(record['title'])}"
    if "now" in record:
        text += f" — now: {one_line(record['now'])}"
    if status and "after" in record:
        text += f" — after {', '.join(record['after'])}"
    return text + (f" — {_ELSEWHERE}" if (part.instance.path, name) in elsewhere else "")


def _remember(memory: Memory, listed: Sequence[tuple[Part, str, dict[str, Any]]]) -> None:
    """Note the fields that a list gave completely."""
    for part, name, record in listed:
        given = {(name, key): record[key] for key in ("title", "now")
                 if key in record and one_line(record[key]) == record[key]}
        memory.show(part, {**given, (name, "status"): record["status"]})


def _record(kernel: Kernel, memory: Memory, instance: Instance, name: str, skill: str) -> Iterator[Section]:
    """Show the work as it is once the skill is open; the state command area writes that change."""
    part = works_part(instance)
    works, archive = read_part(kernel.root, part), read_archive(kernel.root, instance.places["archive"])
    record = begin(works, archive, name, skill)
    note = f"\n\nThis work is {_ELSEWHERE}." if (instance.path, name) in memory.elsewhere() else ""
    if works[name]["status"] == OPEN and (dropped := cancelled_prerequisites(works, archive, record)):
        reasons = "; ".join(f"`{item['work']}`" + (f" ({one_line(item['outcome'])})" if "outcome" in item else "")
                            for item in dropped)
        note += f"\n\nIt came after works that were cancelled: {reasons}. Check that it still makes sense."
    yield Section("record", f"## Work `{name}`\n\n{fenced_value(record)}{note}\n\nKeep it current while you work: "
                  f"`set {instance.address} {part.name}.{name} <field>=<value>`.",
                  partial(memory.show, part, {(name,): record}))
