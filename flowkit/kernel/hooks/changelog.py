"""Edits that ``wait`` or ``changed`` registered, kept for the other sessions that watch the same files.

An edit is registered once, by the session that notices it first. The log lets every other session
learn about it as well, and only once.
"""

from __future__ import annotations

import json
import sqlite3
import time
from typing import Any, Sequence

from ..schema import json_text
from ..sessions.store import Area, Store

_KEEP_SECONDS = 24 * 3600
_KEEP_EVENTS = 200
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
),))


class ChangeLog:
    """Reports about registered edits. Instances are told apart by their folder."""

    def __init__(self, store: Store) -> None:
        self._store = store

    def begin(self, session: str) -> None:
        """Note that a session follows changes from now on. Later calls do not skip anything."""
        with self._store.transaction(_TABLES) as db:
            now = time.time()
            db.execute("""INSERT INTO change_watchers
                          VALUES (?, (SELECT COALESCE(MAX(seq), 0) FROM change_events), ?)
                          ON CONFLICT(session) DO UPDATE SET at=excluded.at""", (session, now))
            db.execute("DELETE FROM change_watchers WHERE at < ?", (now - _KEEP_WATCHERS,))

    def add(self, session: str | None, instance: str, path: str, note: str, report: dict[str, Any]) -> None:
        """Keep a report. ``path`` is where the file was looked for; ``session`` has the report already."""
        now = time.time()
        with self._store.transaction(_TABLES) as db:
            db.execute("INSERT INTO change_events (instance, path, note, report, at) VALUES (?, ?, ?, ?, ?)",
                       (instance, path, note, json_text(report), now))
            seq = db.execute("SELECT MAX(seq) FROM change_events").fetchone()[0]
            if session is not None:
                _mark(db, session, [seq])
            db.execute("DELETE FROM change_events WHERE at < ? OR seq <= ?", (now - _KEEP_SECONDS, seq - _KEEP_EVENTS))

    def take(self, session: str | None, instance: str, path: str, note: str | None) -> list[dict[str, Any]]:
        """Return the reports about a file that the session has not seen, oldest first, and mark them as seen.

        A session that was never announced with :meth:`begin` gets everything that is still kept.
        """
        if session is None:
            return []
        with self._store.transaction(_TABLES) as db:
            rows = db.execute(
                """SELECT seq, report FROM change_events AS event WHERE instance = ? AND (path = ? OR note = ?)
                   AND seq > COALESCE((SELECT since FROM change_watchers WHERE session = ?), 0)
                   AND NOT EXISTS (SELECT 1 FROM change_seen WHERE seq = event.seq AND session = ?) ORDER BY seq""",
                (instance, path, note, session, session)).fetchall()
            _mark(db, session, [row["seq"] for row in rows])
        return [json.loads(row["report"]) for row in rows]


def _mark(db: sqlite3.Connection, session: str, events: Sequence[int]) -> None:
    db.executemany("INSERT OR IGNORE INTO change_seen VALUES (?, ?)", [(seq, session) for seq in events])
