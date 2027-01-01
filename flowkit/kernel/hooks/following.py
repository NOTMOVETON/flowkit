"""What each session is bound to. Only that reaches it without a question."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Literal, Mapping

from ..io.store import Area, Store
from ..project.tree import Project
from ..storage.api import Name

BindingKind = Literal["follow", "work", "wrote"]
_TABLES = Area("following", ((
    # ``target`` is empty for a followed instance, <part>.<name> of a work and the id of a note. Events after
    # ``since`` count, and with ``until`` none after that one.
    """CREATE TABLE bindings (
        session TEXT NOT NULL, instance TEXT NOT NULL, kind TEXT NOT NULL, target TEXT NOT NULL,
        since INTEGER NOT NULL, until INTEGER, PRIMARY KEY(session, instance, kind, target)) WITHOUT ROWID""",
    "CREATE INDEX bindings_instance ON bindings(instance)",
),))


@dataclass(frozen=True)
class Binding:
    """Why a session hears of something: it follows an instance, carries a work or wrote a note.

    ``until`` is set once a work is not carried any more: what happened up to that event is still told.
    """

    session: str
    instance: str
    kind: BindingKind
    target: str
    since: int
    until: int | None = None

    def covers(self, seq: int) -> bool:
        """Tell whether an event with this number lies in the time of the binding."""
        return seq > self.since and (self.until is None or seq <= self.until)


class Following:
    """The bindings of all sessions. Instances are told apart by their folder."""

    def __init__(self, store: Store) -> None:
        self._store = store

    def _add(self, rows: Iterable[tuple[str, str, BindingKind, str, int]]) -> int:
        """Bind sessions. A binding that goes on keeps its beginning. Return how many are new."""
        with self._store.transaction(_TABLES) as db:
            return sum(db.execute(
                """INSERT INTO bindings VALUES (?, ?, ?, ?, ?, NULL) ON CONFLICT(session, instance, kind, target)
                   DO UPDATE SET since=excluded.since, until=NULL WHERE until IS NOT NULL""", row).rowcount
                for row in rows)

    def follow(self, session: str, instance: str, since: int) -> bool:
        """Bind a session to an instance; return whether it was not before."""
        return self._add([(session, instance, "follow", "", since)]) > 0

    def wrote(self, session: str, instance: str, note: str, since: int) -> bool:
        """Remember that a session registered a text of a note; return whether that is new."""
        return self._add([(session, instance, "wrote", note, since)]) > 0

    def carry(self, session: str, instance: str, work: str, since: int) -> bool:
        """Remember that a session carries a work; return whether it did not before."""
        return self._add([(session, instance, "work", work, since)]) > 0

    def put_down(self, instance: str, work: str, until: int, *, but: str | None = None) -> list[str]:
        """End the carrying of a work after an event, for all sessions or all ``but`` one; return them."""
        with self._store.transaction(_TABLES) as db:
            where, values = "instance = ? AND kind = 'work' AND target = ? AND until IS NULL AND session IS NOT ?", (
                instance, work, but)
            found = [row["session"] for row in db.execute(f"SELECT session FROM bindings WHERE {where}", values)]
            db.execute(f"UPDATE bindings SET until = ? WHERE {where}", (until, *values))
        return found

    def unfollow(self, session: str, instance: str) -> bool:
        """End everything that binds a session to an instance; return whether there was anything."""
        with self._store.transaction(_TABLES) as db:
            return db.execute("DELETE FROM bindings WHERE session = ? AND instance = ?",
                              (session, instance)).rowcount > 0

    def forget(self, sessions: Iterable[str]) -> None:
        """Drop the bindings of sessions that are gone."""
        with self._store.transaction(_TABLES) as db:
            db.executemany("DELETE FROM bindings WHERE session = ?", [(session,) for session in sessions])

    def of_session(self, session: str) -> list[Binding]:
        """Return the bindings of a session."""
        return self._select("session = ?", session)

    def of_instance(self, instance: str) -> list[Binding]:
        """Return the bindings of all sessions to an instance."""
        return self._select("instance = ?", instance)

    def carried(self) -> list[Binding]:
        """Return the works that are carried now, by all sessions."""
        return self._select("kind = 'work' AND until IS NULL")

    def carriers(self, instance: str, work: str) -> list[Binding]:
        """Return the active bindings of one work."""
        return self._select("kind = 'work' AND until IS NULL AND instance = ? AND target = ?", instance, work)

    def _select(self, where: str, *values: Any) -> list[Binding]:
        if not self._store.exists:
            return []
        with self._store.transaction(_TABLES, write=False) as db:
            rows = db.execute(f"SELECT * FROM bindings WHERE {where} ORDER BY instance, kind, target", values).fetchall()
        return [Binding(**dict(row)) for row in rows]

    def move_folder(self, old: str, new: str) -> None:
        """Let the bindings to an instance follow its folder."""
        self._store.rename(_TABLES, {"bindings": ["instance"]}, old, new)

    def rename(self, project: Project, names: Mapping[Name, Name]) -> None:
        """Let bindings to notes follow those that got another address or id."""
        folders = {address: folder for folder, address in project.addresses.items()}
        moves = {(folders[old], note): (folders[new], other) for (old, note), (new, other) in names.items()
                 if old in folders and new in folders}
        if not moves or not self._store.exists:
            return
        with self._store.transaction(_TABLES) as db:
            rows = [row for place in moves for row in db.execute(
                "SELECT * FROM bindings WHERE kind = 'wrote' AND instance = ? AND target = ?", place).fetchall()]
            db.executemany("DELETE FROM bindings WHERE kind = 'wrote' AND instance = ? AND target = ?", list(moves))
            for row in rows:
                instance, target = moves[row["instance"], row["target"]]
                db.execute("INSERT OR IGNORE INTO bindings VALUES (?, ?, 'wrote', ?, ?, ?)",
                           (row["session"], instance, target, row["since"], row["until"]))
