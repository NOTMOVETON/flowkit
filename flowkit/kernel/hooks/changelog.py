"""Edits that ``wait`` or ``changed`` registered, kept for the other sessions that watch the same files.

An edit is registered once, by the session that notices it first. The log lets every other session
learn about it as well. A report counts as seen by a session only when its wrapper has confirmed that
the answer was written, so an answer that got lost comes again.
"""

from __future__ import annotations

import json
import time
from typing import Any, Collection
from uuid import uuid4

from ..schema import json_text
from ..io.store import Area, Store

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
), (
    """CREATE TABLE change_told (
        token TEXT PRIMARY KEY, session TEXT NOT NULL, events TEXT NOT NULL, at REAL NOT NULL) WITHOUT ROWID""",
)))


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

    def add(self, instance: str, path: str, note: str, report: dict[str, Any]) -> None:
        """Keep a report. ``path`` is where the file was looked for."""
        now = time.time()
        with self._store.transaction(_TABLES) as db:
            db.execute("INSERT INTO change_events (instance, path, note, report, at) VALUES (?, ?, ?, ?, ?)",
                       (instance, path, note, json_text(report), now))
            seq = db.execute("SELECT MAX(seq) FROM change_events").fetchone()[0]
            db.execute("DELETE FROM change_events WHERE at < ? OR seq <= ?", (now - _KEEP_SECONDS, seq - _KEEP_EVENTS))

    def unseen(self, session: str | None, instance: str, path: str, note: str | None) -> dict[int, dict[str, Any]]:
        """Return the reports about a file that the session has not seen by number, oldest first.

        A session that was never announced with :meth:`begin` gets everything that is still kept.
        """
        if session is None:
            return {}
        with self._store.transaction(_TABLES, write=False) as db:
            rows = db.execute(
                """SELECT seq, report FROM change_events AS event WHERE instance = ? AND (path = ? OR note = ?)
                   AND seq > COALESCE((SELECT since FROM change_watchers WHERE session = ?), 0)
                   AND NOT EXISTS (SELECT 1 FROM change_seen WHERE seq = event.seq AND session = ?) ORDER BY seq""",
                (instance, path, note, session, session)).fetchall()
        return {row["seq"]: json.loads(row["report"]) for row in rows}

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
