"""Describe changes for the agent that made them: what to link, to fix and whom it concerns."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Collection, Sequence

from .model import Change, Registered
from .prose_index import Note, ProseIndex
from .refs import Ref

if TYPE_CHECKING:
    from .service import Storage


def registrations(storage: Storage, items: Sequence[Registered], *, unavailable: Collection[str] = (),
                  ) -> list[dict[str, Any]]:
    """Describe registrations using the prose of the available files."""
    index = ProseIndex(storage, unavailable=unavailable)
    return [{"status": item.change.event if item.change else "unchanged", "path": item.path,
             **item.entry.shown(), **index.report(item.instance, item.path),
             **(_consequences(index, item.change) if item.change else {})} for item in items]


def moves(storage: Storage, changes: Sequence[Change]) -> list[dict[str, Any]]:
    """Describe the moves found by a check."""
    if not changes:
        return []
    index = ProseIndex(storage)
    return [{"path": change.path, "id": change.entry.id, **index.report(change.instance, change.path),
             **_consequences(index, change)} for change in changes]


def _consequences(index: ProseIndex, change: Change) -> dict[str, Any]:
    """Name the notes that rely on a changed note and the prose that leads to its old path."""
    address = change.instance.address
    result: dict[str, Any] = {}
    if change.previous_path:
        result["previous_path"] = change.previous_path
        moved = Note(address, change.instance.path, change.path, change.entry)
        stale = [{"note": str(Ref(note.entry.id, note.address).seen_from(address)), "link": link.written,
                  "line": link.line} for note, link in index.stale(moved, change.previous_path)]
        if stale:
            result["stale_prose"] = stale
    if change.dependents:
        result["dependents"] = [item.seen_from(address) for item in change.dependents]
    return result
