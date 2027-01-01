"""Works that others create, change or close, and who carries which work."""

from __future__ import annotations

from contextlib import contextmanager
import json
from typing import TYPE_CHECKING, Any, Iterator, Mapping

from ..errors import KernelError
from ..io.store import Area, Store
from ..project.tree import Instance
from ..schema import json_text
from ..state.api import ACTIVE, Part, StateService
from .changelog import ChangeLog, Event
from .following import Binding, Following
from .news import attend, material_notes, tell
from .signals import signal
from .texts import work_text

if TYPE_CHECKING:
    from ..api import Kernel

_Records = dict[str, dict[str, Any]]
# FlowKit fills it with every change, so it says nothing by itself.
_FILLED = "updated"
_TABLES = Area("works", ((
    """CREATE TABLE known_works (
        instance TEXT NOT NULL, part TEXT NOT NULL, records TEXT NOT NULL, PRIMARY KEY(instance, part))
        WITHOUT ROWID""",
),))


class KnownWorks:
    """The works of each part as they were when somebody last compared them."""

    def __init__(self, store: Store) -> None:
        self._store = store

    def get(self, part: Part) -> _Records | None:
        """Return the records of a part, or ``None`` when they were never compared."""
        with self._store.transaction(_TABLES, write=False) as db:
            row = db.execute("SELECT records FROM known_works WHERE instance = ? AND part = ?",
                             (part.instance.path, part.name)).fetchone()
        return json.loads(row["records"]) if row else None

    def put(self, part: Part, records: _Records) -> None:
        """Remember the records of a part."""
        with self._store.transaction(_TABLES) as db:
            db.execute("INSERT OR REPLACE INTO known_works VALUES (?, ?, ?)",
                       (part.instance.path, part.name, json_text(records)))


    def move_folder(self, old: str, new: str) -> None:
        """Let the works of an instance follow its folder."""
        self._store.rename(_TABLES, {"known_works": ["instance"]}, old, new)


class Works:
    """Compares the works of instances. The caller holds the project lock."""

    def __init__(self, kernel: Kernel) -> None:
        self._kernel = kernel
        self._known = KnownWorks(kernel.database)
        self._following = Following(kernel.database)

    def notice(self, state: StateService, instance: Instance) -> None:
        """Report what somebody outside did to the works since they were last compared."""
        for part, records in self._read(state, instance):
            known = self._known.get(part)
            if known is not None and known != records:
                self._compare(state, part, known, records, None)
            if known != records:
                self._known.put(part, records)

    @contextmanager
    def surround(self, state: StateService, instance: Instance, activate: str | None = None) -> Iterator[None]:
        """Report what the session does to the works inside the block, apart from what others did before."""
        bound = self._bound(instance)
        if bound:
            self.notice(state, instance)
        before = {part.name: records for part, records in self._read(state, instance)}
        yield
        for part, records in self._read(state, instance):
            if before.get(part.name, records) != records or (activate and activate.startswith(f"{part.name}.")):
                self._compare(state, part, before.get(part.name, records), records, self._kernel.author, activate)
            if bound or self._bound(instance):
                self._known.put(part, records)

    def _bound(self, instance: Instance) -> bool:
        return any(item.kind != "wrote" and item.until is None for item in self._following.of_instance(instance.path))

    def _read(self, state: StateService, instance: Instance) -> Iterator[tuple[Part, _Records]]:
        for part in state.works_parts(instance):
            try:
                yield part, state.read(part)
            except KernelError:
                continue  # It is damaged now; the next comparison sees what became of it.

    def _compare(self, state: StateService, part: Part, old: _Records, new: _Records, author: str | None,
                 activate: str | None = None) -> None:
        folder, closed = part.instance.path, state.closed(part) if old.keys() - new.keys() else {}
        told = self._bound(part.instance)
        for name in dict.fromkeys((*old, *new)):
            before, after, work = old.get(name), new.get(name), f"{part.name}.{name}"
            fields = _differences(before or {}, after or {})
            changed = before is None or after is None or bool(fields)
            was, active = ((item or {}).get("status") == ACTIVE for item in (before, after))
            taking = work == activate and active and author is not None
            closing = after is None and name in closed
            carriers = self._following.carriers(folder, work) if was and (taking or closing) else []
            displaced = [item.session for item in carriers if item.session != author] if taking else []
            if told and (changed or displaced):
                record = after or closed.get(name) or before or {}
                event = "new" if before is None else "changed" if after is not None else "closed" if closing else "gone"
                report = {"instance": part.instance.address, "work": work, "event": event, "changed": True,
                          "status": record.get("status"), **({"fields": fields} if event == "changed" else {}),
                          **({"urgent": True} if record.get("urgent") else {})}
                seq = tell(self._kernel, Event(folder, "work", "", work, {**report, "text": work_text(report, record)},
                                               author, ruled=changed), {}, displaced=displaced,
                           takeover=work_text(report, record, takeover=True) if displaced else None)
                if closing and carriers and before is not None:
                    self._keep_closing_news(state, part.instance, before, carriers, seq)
            if was and not active:
                signal(self._kernel.root, self._following.put_down(folder, work, ChangeLog(self._kernel.database).last()))
            elif active and author is not None and (taking or not was):
                take_up(self._kernel, author, folder, work, alone=True)

    def _keep_closing_news(self, state: StateService, instance: Instance, record: Mapping[str, Any],
                           carriers: list[Binding], closing: int) -> None:
        """Keep the original event numbers, so acknowledgment through any binding still counts."""
        log = ChangeLog(self._kernel.database)
        notes = frozenset(material_notes(state.storage.project, instance, record.get("materials", ())))
        pending = ((carrier.session, seq)
                   for carrier in carriers
                   for seq, event in log.news(carrier.session, carrier.since).items()
                   if seq == closing or (
                       seq < closing and event.kind == "note" and (event.instance, event.name) in notes))
        log.keep(instance.path, pending)


def _differences(before: Mapping[str, Any], after: Mapping[str, Any]) -> dict[str, Any]:
    """Return the fields that differ with their new values; ``None`` for one that was cleared."""
    return {name: after.get(name) for name in dict.fromkeys((*before, *after))
            if name != _FILLED and before.get(name) != after.get(name)}


def take_up(kernel: Kernel, session: str, folder: str, work: str, *, alone: bool) -> None:
    """Let a session carry a work, given as ``<part>.<name>``. ``alone`` ends that for all others."""
    following, last = Following(kernel.database), ChangeLog(kernel.database).last()
    sessions = following.put_down(folder, work, last, but=session) if alone else []
    if following.carry(session, folder, work, last):
        attend(kernel, session)
        sessions.append(session)
    signal(kernel.root, sessions)
