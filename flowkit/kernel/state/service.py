"""Reading and changing the state parts of a project during one command."""

from __future__ import annotations

from datetime import date
from typing import Any, Sequence

from ..errors import KernelError
from ..storage.service import Storage
from .kinds import KINDS, read_part, write_part
from .memory import Memory
from .ops import FieldPath, Op, apply, is_empty, parse_op, pick, same
from .parts import Part, Update


class State:
    """The state parts of a project. To write, create it and use it inside the project lock."""

    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.today = date.today().isoformat()

    def read(self, part: Part) -> dict[str, Any]:
        """Return the content of a part as it is on disk now."""
        return read_part(self.storage.root, part)

    def write(self, part: Part, content: dict[str, Any]) -> None:
        """Write content that has been checked already."""
        write_part(self.storage.root, part, content)

    def checked(self, part: Part, content: Any) -> dict[str, Any]:
        """Check complete new content, for example from an operation, and return it normalized."""
        if not isinstance(content, dict):
            raise KernelError("invalid_value", f"The state part {part.name} must be a mapping.", part=part.name)
        return KINDS[part.kind].validate(part, content)

    def replace(self, part: Part, content: Any) -> None:
        """Check complete new content and write it."""
        self.write(part, self.checked(part, content))


def update(state: State, memory: Memory, part: Part, record: str | None, operations: Sequence[str]) -> dict[str, Any]:
    """Apply the operations of one ``set`` to a record or a document, all or none.

    Return ``status`` (``created``, ``changed``, ``unchanged`` or one of the kind), ``fields``
    with the named fields, or all of a new record, as they are now, and what the kind reports.
    A value that the session has not seen is never overwritten without telling it first.
    """
    kind = KINDS[part.kind]
    base = kind.record_path(part, record)
    ops = [kind.prepare(part, parse_op(text, nested=kind.nested)) for text in operations]
    before = pick(state.read(part), base)
    changed = {op.path: current for op in ops if op.action == "set"
               and not is_empty(current := pick(before, op.path)) and not same(current, op.value)
               and memory.differs(part, (*base, *op.path), current)}
    if changed:
        memory.show(part, {(*base, *path): current for path, current in changed.items()})
        values = {".".join(path): current for path, current in changed.items()}
        field, current = next(iter(values.items()))
        raise KernelError("field_changed", f"{', '.join(values)} changed since this session last saw it. Look at the "
                          "current value and repeat the command to replace it.", field=field, current=current,
                          changed=values)
    after = apply(ops, before or {})
    if before is None and not after and base:
        raise KernelError("unknown_record", f"{part.name} has no record {record!r}.", part=part.name, record=record)
    if before is not None and same(before, after):
        return _answer(memory, part, base, ops, "unchanged", before)
    report = kind.commit(state, part, Update(record, before, after, frozenset(op.path[0] for op in ops)))
    written = pick(state.read(part), base)
    if written is None:
        return report
    return {**_answer(memory, part, base, ops, "created" if before is None else "changed", written), **report}


def remove(state: State, memory: Memory, part: Part, record: str | None) -> dict[str, Any]:
    """Remove a whole record. One that is not as the session last saw it is shown first and stays."""
    if part.kind != "records":
        raise KernelError("invalid_request", "Only a record of a part of the kind records can be removed. Close a work "
                          "with status=cancelled, and clear a field with <field>=.", part=part.name, kind=part.kind)
    kind = KINDS[part.kind]
    base = kind.record_path(part, record)
    before = pick(state.read(part), base)
    if before is None:
        raise KernelError("unknown_record", f"{part.name} has no record {record!r}.", part=part.name, record=record)
    if memory.differs(part, base, before):
        memory.show(part, {base: before})
        raise KernelError("field_changed", f"This session has not seen {part.name}.{record} as it is now. Look at it "
                          "and repeat the command to remove it.", field=record, current=before)
    report = kind.commit(state, part, Update(record, before, {}, frozenset(before)))
    memory.show(part, {base: None})
    return report


def _answer(memory: Memory, part: Part, base: FieldPath, ops: Sequence[Op], status: str,
            entry: dict[str, Any]) -> dict[str, Any]:
    """Describe the outcome and remember that the session gets to see these fields."""
    if status == "created":
        # FlowKit may have filled fields too, so the session is told all of them.
        memory.show(part, {base: entry})
        return {"status": status, "fields": entry}
    memory.show(part, {(*base, *op.path): pick(entry, op.path) for op in ops})
    return {"status": status, "fields": {op.field: pick(entry, op.path) for op in ops}}
