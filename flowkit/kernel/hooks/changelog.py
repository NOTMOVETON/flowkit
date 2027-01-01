"""What happened to notes, files and works, kept until every session it concerns was told.

An edit is registered once, by whoever notices it first. The log lets every session that waits for the
file or is bound to it learn about it. A report counts as seen by a session only when its wrapper has
confirmed that the answer was written, so an answer that got lost comes again.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from sqlite3 import Row
import time
from typing import Any, Collection, Iterable, Literal, Mapping
from uuid import uuid4

from ..io.store import Area, Store
from ..project.tree import Project
from ..schema import json_text
from ..storage.api import Name

EventKind = Literal["note", "file", "work"]
_KEEP_SECONDS = 24 * 3600
_KEEP_EVENTS = 500
_KEEP_WATCHERS = 30 * 24 * 3600
_TABLES = Area("changes", ((
    """CREATE TABLE change_events (
        seq INTEGER PRIMARY KEY AUTOINCREMENT, instance TEXT NOT NULL, path TEXT NOT NULL, note TEXT NOT NULL,
        report TEXT NOT NULL, at REAL NOT NULL)""",
    "CREATE INDEX change_events_note ON change_events(instance, note)",
    """CREATE TABLE change_seen (
        seq INTEGER NOT NULL REFERENCES change_events(seq) ON DELETE CASCADE, session TEXT NOT NULL,
        PRIMARY KEY(seq, session)) WITHOUT ROWID""",
    "CREATE TABLE change_watchers (session TEXT PRIMARY KEY, since INTEGER NOT NULL, at REAL NOT NULL) WITHOUT ROWID",
), (
    """CREATE TABLE change_told (
        token TEXT PRIMARY KEY, session TEXT NOT NULL, events TEXT NOT NULL, at REAL NOT NULL) WITHOUT ROWID""",
), (
    "ALTER TABLE change_events ADD COLUMN kind TEXT NOT NULL DEFAULT 'note'",
    "ALTER TABLE change_events ADD COLUMN author TEXT",
    "ALTER TABLE change_events ADD COLUMN ruled INTEGER NOT NULL DEFAULT 1",
), (
    """CREATE TABLE change_kept (
        session TEXT NOT NULL, instance TEXT NOT NULL,
        seq INTEGER NOT NULL REFERENCES change_events(seq) ON DELETE CASCADE,
        takeover TEXT, PRIMARY KEY(session, instance, seq)) WITHOUT ROWID""",
    "CREATE INDEX change_kept_event ON change_kept(seq)",
), (
    """CREATE TABLE change_note_names (
        seq INTEGER PRIMARY KEY REFERENCES change_events(seq) ON DELETE CASCADE,
        instance TEXT NOT NULL, note TEXT NOT NULL)""",
)))


@dataclass(frozen=True)
class Event:
    """One thing that happened in the instance of a folder.

    ``name`` is the id of a note, ``<part>.<name>`` of a work, and empty for a file that is no note yet;
    ``path`` is empty for a work. ``author`` is the session that did it, absent when it was somebody
    outside. ``ruled`` tells whether a change rule covers the file. Ordinary work changes count for followers too.
    """

    instance: str
    kind: EventKind
    path: str
    name: str
    report: Mapping[str, Any]
    author: str | None = None
    ruled: bool = True
    moved_note: tuple[str, str] | None = None

    @property
    def note_key(self) -> tuple[str, str]:
        """Name the note by its present folder and id for bindings that follow the note itself."""
        return self.moved_note or (self.instance, self.name)


class ChangeLog:
    """Reports about events. Instances are told apart by their folder."""

    def __init__(self, store: Store) -> None:
        self._store = store

    def begin(self, session: str) -> list[str]:
        """Note that a session is there and may wait for notes from now on; later calls do not skip anything.

        Return the sessions that are forgotten, because they were not there for a long time.
        """
        with self._store.transaction(_TABLES) as db:
            now = time.time()
            db.execute("""INSERT INTO change_watchers
                          VALUES (?, (SELECT COALESCE(MAX(seq), 0) FROM change_events), ?)
                          ON CONFLICT(session) DO UPDATE SET at=excluded.at""", (session, now))
            old = [row["session"] for row in db.execute("SELECT session FROM change_watchers WHERE at < ?",
                                                        (now - _KEEP_WATCHERS,)).fetchall()]
            db.executemany("DELETE FROM change_watchers WHERE session = ?", [(item,) for item in old])
            db.executemany("DELETE FROM change_kept WHERE session = ?", [(item,) for item in old])
        return old

    def last(self) -> int:
        """Return the number of the last event."""
        with self._store.transaction(_TABLES, write=False) as db:
            return db.execute("SELECT COALESCE(MAX(seq), 0) FROM change_events").fetchone()[0]

    def add(self, event: Event, *, displaced: Collection[str] = (), takeover: str | None = None) -> int:
        """Keep an event with any takeover recipients and return its number."""
        now = time.time()
        with self._store.transaction(_TABLES) as db:
            seq = db.execute("INSERT INTO change_events (instance, path, note, report, at, kind, author, ruled) "
                             "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                             (event.instance, event.path, event.name, json_text(event.report), now, event.kind,
                              event.author, event.ruled)).lastrowid
            assert seq is not None
            if displaced:
                db.executemany("INSERT INTO change_kept VALUES (?, ?, ?, ?)",
                               [(session, event.instance, seq, takeover) for session in displaced])
            db.execute("DELETE FROM change_events WHERE at < ? OR seq <= ?", (now - _KEEP_SECONDS, seq - _KEEP_EVENTS))
        return seq

    def unseen(self, session: str | None, instance: str, path: str, note: str | None) -> dict[int, dict[str, Any]]:
        """Return what others did to one note and the session has not seen, by number, oldest first.

        A session that was never announced with :meth:`begin` gets everything that is still kept.
        """
        if session is None:
            return {}
        with self._store.transaction(_TABLES, write=False) as db:
            rows = db.execute(
                """SELECT seq, report FROM change_events AS event WHERE instance = ? AND kind = 'note'
                   AND (path = ? OR note = ?) AND author IS NOT ?
                   AND seq > COALESCE((SELECT since FROM change_watchers WHERE session = ?), 0)
                   AND NOT EXISTS (SELECT 1 FROM change_seen WHERE seq = event.seq AND session = ?) ORDER BY seq""",
                (instance, path, note, session, session, session)).fetchall()
        return {row["seq"]: json.loads(row["report"]) for row in rows}

    def news(self, session: str, since: int) -> dict[int, Event]:
        """Return everything others did after an event and the session has not seen, by number, oldest first."""
        with self._store.transaction(_TABLES, write=False) as db:
            rows = db.execute(
                """SELECT event.*, moved.instance AS note_folder, moved.note AS note_id
                   FROM change_events AS event LEFT JOIN change_note_names AS moved USING(seq)
                   WHERE event.seq > ? AND author IS NOT ?
                   AND NOT EXISTS (SELECT 1 FROM change_seen WHERE seq = event.seq AND session = ?) ORDER BY event.seq""",
                (since, session, session)).fetchall()
        return {row["seq"]: _event(row, moved_note=(row["note_folder"], row["note_id"])
                                  if row["note_folder"] is not None else None) for row in rows}

    def keep(self, instance: str, deliveries: Iterable[tuple[str, int]]) -> None:
        """Keep event numbers for sessions whose work binding ends."""
        rows = [(session, instance, seq) for session, seq in deliveries]
        if rows:
            with self._store.transaction(_TABLES) as db:
                db.executemany(
                    "INSERT OR IGNORE INTO change_kept SELECT ?, ?, seq, NULL FROM change_events WHERE seq = ?", rows)

    def kept(self, session: str, instance: str | None) -> dict[int, Event]:
        """Return unconfirmed events kept when carrying ended, scoped to the instance of the work."""
        with self._store.transaction(_TABLES, write=False) as db:
            rows = db.execute(
                """SELECT event.*, MAX(kept.takeover) AS takeover FROM change_kept AS kept
                   JOIN change_events AS event USING(seq)
                   WHERE kept.session = ? AND (? IS NULL OR kept.instance = ?)
                   AND NOT EXISTS (SELECT 1 FROM change_seen WHERE seq = event.seq AND session = ?)
                   GROUP BY event.seq ORDER BY event.seq""", (session, instance, instance, session)).fetchall()
        return {row["seq"]: _event(row, takeover=row["takeover"]) for row in rows}

    def drop_kept(self, session: str, instance: str) -> None:
        """Forget events kept for a session that explicitly left the instance."""
        with self._store.transaction(_TABLES) as db:
            db.execute("DELETE FROM change_kept WHERE session = ? AND instance = ?", (session, instance))

    def rename(self, project: Project, names: Mapping[Name, Name]) -> None:
        """Keep the current note names separately from the historical reports and their original instances."""
        folders = {address: folder for folder, address in project.addresses.items()}
        moves = {(folders[old], note): (folders[new], other) for (old, note), (new, other) in names.items()
                 if old in folders and new in folders and (old, note) != (new, other)}
        if not moves or not self._store.exists:
            return
        with self._store.transaction(_TABLES) as db:
            rows = db.execute(
                """SELECT event.seq, COALESCE(moved.instance, event.instance) AS instance,
                          COALESCE(moved.note, event.note) AS note
                   FROM change_events AS event LEFT JOIN change_note_names AS moved USING(seq)
                   WHERE event.kind = 'note'""").fetchall()
            db.executemany("INSERT OR REPLACE INTO change_note_names VALUES (?, ?, ?)",
                           [(row["seq"], *target) for row in rows
                            if (target := moves.get((row["instance"], row["note"]))) is not None])

    def move_folder(self, old: str, new: str) -> None:
        """Let the source instances, current note names and retained reports follow a moved folder."""
        self._store.rename(_TABLES, {table: ["instance"] for table in
                                    ("change_events", "change_note_names", "change_kept")}, old, new)

    def prepare(self, session: str, events: Collection[int]) -> str:
        """Note which reports an answer gives and return the token that confirms it."""
        token, now = uuid4().hex, time.time()
        with self._store.transaction(_TABLES) as db:
            db.execute("INSERT INTO change_told VALUES (?, ?, ?, ?)", (token, session, json_text(list(events)), now))
            db.execute("DELETE FROM change_told WHERE at < ?", (now - _KEEP_SECONDS,))
        return token

    def acknowledge(self, session: str, token: str) -> bool:
        """Mark the reports of a confirmed answer as seen. An unknown or used token changes nothing."""
        with self._store.transaction(_TABLES) as db:
            row = db.execute("SELECT events FROM change_told WHERE token=? AND session=?", (token, session)).fetchone()
            if row is None:
                return False
            db.execute("DELETE FROM change_told WHERE token=?", (token,))
            # A report may have been dropped since, because the log keeps only the latest ones.
            db.executemany("INSERT OR IGNORE INTO change_seen SELECT seq, ? FROM change_events WHERE seq = ?",
                           [(session, seq) for seq in json.loads(row["events"])])
        return True


def _event(row: Row, *, takeover: str | None = None, moved_note: tuple[str, str] | None = None) -> Event:
    report = json.loads(row["report"])
    if takeover is not None:
        report.update(taken_over=True, text=takeover)
    return Event(row["instance"], row["kind"], row["path"], row["note"], report, row["author"],
                 bool(row["ruled"]), moved_note)
