"""Which edits of notes a session did not make itself, so that it asks the owner about them."""

from __future__ import annotations

import sqlite3
import time
from typing import Collection, Iterable, Mapping

from ..io.store import Area, Store, session_key
from ..project.tree import Project
from ..storage.api import Name

_FORGET_SECONDS = 30 * 24 * 3600
_EDIT_SECONDS = 120
_TABLES = Area("outside", ((
    """CREATE TABLE first_checks (
        session TEXT NOT NULL, instance TEXT NOT NULL, at REAL NOT NULL,
        PRIMARY KEY(session, instance)) WITHOUT ROWID""",
    # A row without a digest used to cover both registration and preparation for editing.
    """CREATE TABLE outside_edits (
        session TEXT NOT NULL, instance TEXT NOT NULL, note TEXT NOT NULL, digest TEXT,
        told INTEGER NOT NULL DEFAULT 0, at REAL NOT NULL,
        PRIMARY KEY(session, instance, note)) WITHOUT ROWID""",
), (
    # Old rows cannot distinguish an actual registration from a long-abandoned preparation.
    "DELETE FROM outside_edits WHERE digest IS NULL",
    "ALTER TABLE outside_edits ADD COLUMN prepared TEXT",
)))


class OutsideEdits:
    """The marks of one session; without a session nothing is remembered.

    A mark names a note by id and holds the digest that was registered when an outside edit was found.
    A preparation records the clean digest for one imminent edit, while a registration makes the note known.
    Instances are told apart by their folder.
    """

    def __init__(self, store: Store, session: str | None) -> None:
        self._store = store
        self._session = session_key(session) if session is not None else None

    def check(self, instance: str, changed: Mapping[str, str], missing: Collection[str] = ()) -> set[str]:
        """Take note of a check that found these notes edited, by id with their registered digests.

        The mark of a note whose file is ``missing`` stays: the file may have been moved.

        The first check of an instance in a session finds the edits of others; what later checks find
        is the session's own work. Return the notes whose mark stands. A session that does nothing for a long
        time is forgotten.
        """
        if self._session is None:
            return set()
        now = time.time()
        with self._store.transaction(_TABLES) as db:
            if not self._looked(db, instance):
                self._find(db, instance, changed, now)
                _forget_absent(db, now - _FORGET_SECONDS)
            db.execute("INSERT OR REPLACE INTO first_checks VALUES (?, ?, ?)", (self._session, instance, now))
        marked = self.marked(instance)
        self._drop(instance, [note for note in marked if note not in changed and note not in missing])
        return {note for note, digest in marked.items() if changed.get(note) == digest}

    def meet(self, instance: str, changed: Mapping[str, str]) -> None:
        """Mark these edited notes, given as in :meth:`check`, if the session has never checked their instance.

        That is no check: what the session did not name, it still has to look at.
        """
        if self._session is None or not changed:
            return
        with self._store.transaction(_TABLES) as db:
            if not self._looked(db, instance):
                self._find(db, instance, changed, time.time())

    def mark(self, instance: str, note: str, digest: str) -> bool:
        """Mark one edited note. Return whether the session hears of it for the first time."""
        if self._session is None:
            return False
        with self._store.transaction(_TABLES) as db:
            row = db.execute("SELECT digest, told FROM outside_edits WHERE session=? AND instance=? AND note=?",
                             (self._session, instance, note)).fetchone()
            told = row is not None and row["digest"] == digest and row["told"]
            db.execute("INSERT OR REPLACE INTO outside_edits VALUES (?, ?, ?, ?, 1, ?, NULL)",
                       (self._session, instance, note, digest, time.time()))
        return not told

    def marked(self, instance: str) -> dict[str, str]:
        """Return the marked notes with the digests that were registered when they were marked."""
        if self._session is None:
            return {}
        with self._store.transaction(_TABLES, write=False) as db:
            rows = db.execute("SELECT note, digest FROM outside_edits WHERE session=? AND instance=? "
                              "AND digest IS NOT NULL", (self._session, instance)).fetchall()
        return {row["note"]: row["digest"] for row in rows}

    def prepare_edit(self, instance: str, note: str, digest: str) -> None:
        """Remember a clean file about to be edited, unless its registration already makes it known."""
        if self._session is None:
            return
        with self._store.transaction(_TABLES) as db:
            db.execute("""INSERT INTO outside_edits VALUES (?, ?, ?, NULL, 0, ?, ?)
                          ON CONFLICT(session, instance, note) DO UPDATE SET digest=NULL, told=0,
                              at=excluded.at, prepared=excluded.prepared
                          WHERE digest IS NOT NULL OR prepared IS NOT NULL""",
                       (self._session, instance, note, time.time(), digest))

    def own(self, instance: str, notes: Iterable[str]) -> None:
        """Remember that this session registered these notes, consuming any preparations."""
        if self._session is None:
            return
        now = time.time()
        with self._store.transaction(_TABLES) as db:
            db.executemany("INSERT OR REPLACE INTO outside_edits VALUES (?, ?, ?, NULL, 0, ?, NULL)",
                           [(self._session, instance, note, now) for note in notes])

    def settle(self, instance: str, notes: Iterable[str]) -> None:
        """Remove the marks of all sessions from notes that have their registered text again."""
        with self._store.transaction(_TABLES) as db:
            db.executemany("DELETE FROM outside_edits WHERE instance=? AND note=? "
                           "AND (digest IS NOT NULL OR prepared IS NOT NULL)", [(instance, note) for note in notes])

    def rename(self, project: Project, names: Mapping[Name, Name]) -> None:
        """Let the marks of all sessions follow notes that got another address or id."""
        if not self._store.exists:
            return
        folders = {address: folder for folder, address in project.addresses.items()}
        moves = {(folders[old], note): (folders[new], other) for (old, note), (new, other) in names.items()
                 if old in folders and new in folders}
        with self._store.transaction(_TABLES) as db:
            rows = [row for place in moves
                    for row in db.execute("SELECT * FROM outside_edits WHERE instance=? AND note=?", place).fetchall()]
            db.executemany("DELETE FROM outside_edits WHERE instance=? AND note=?", list(moves))
            db.executemany("INSERT OR REPLACE INTO outside_edits VALUES (?, ?, ?, ?, ?, ?, ?)",
                           [(row["session"], *moves[row["instance"], row["note"]], row["digest"], row["told"], row["at"],
                             row["prepared"]) for row in rows])

    def looked(self, instance: str) -> bool:
        """Tell whether the session has checked an instance before; without a session there is nothing to remember."""
        if self._session is None:
            return True
        with self._store.transaction(_TABLES, write=False) as db:
            return self._looked(db, instance)

    def move_folder(self, old: str, new: str) -> None:
        """Let what all sessions know about an instance follow its folder. What they learned there later stays."""
        if not self._store.exists:
            return
        with self._store.transaction(_TABLES) as db:
            db.execute("""DELETE FROM outside_edits AS former WHERE instance = ? AND EXISTS (
                              SELECT 1 FROM outside_edits AS later WHERE later.instance = ? AND later.at >= former.at
                              AND later.session = former.session AND later.note = former.note)""", (old, new))
        self._store.rename(_TABLES, {"first_checks": ["instance"], "outside_edits": ["instance"]}, old, new)

    def _looked(self, db: sqlite3.Connection, instance: str) -> bool:
        return db.execute("SELECT 1 FROM first_checks WHERE session=? AND instance=?",
                          (self._session, instance)).fetchone() is not None

    def _find(self, db: sqlite3.Connection, instance: str, changed: Mapping[str, str], now: float) -> None:
        """Mark edits from before the session, except for known notes and recent preparations at this digest."""
        db.executemany("""INSERT INTO outside_edits VALUES (?, ?, ?, ?, 0, ?, NULL)
                          ON CONFLICT(session, instance, note) DO UPDATE SET digest=excluded.digest, told=0,
                              at=excluded.at, prepared=NULL
                          WHERE (digest IS NOT NULL AND digest != excluded.digest)
                             OR (prepared IS NOT NULL AND
                                 (prepared != excluded.digest OR at < ? OR at > excluded.at))""",
                       [(self._session, instance, note, digest, now, now - _EDIT_SECONDS)
                        for note, digest in changed.items()])

    def _drop(self, instance: str, notes: Iterable[str]) -> None:
        with self._store.transaction(_TABLES) as db:
            db.executemany("DELETE FROM outside_edits WHERE session=? AND instance=? AND note=?",
                           [(self._session, instance, note) for note in notes])


def _forget_absent(db: sqlite3.Connection, limit: float) -> None:
    """Drop all that is known of sessions that have done nothing since ``limit``."""
    present = "SELECT session FROM first_checks WHERE at >= ? UNION SELECT session FROM outside_edits WHERE at >= ?"
    gone = db.execute(f"SELECT session FROM (SELECT session FROM first_checks UNION SELECT session FROM outside_edits) "
                      f"WHERE session NOT IN ({present})", (limit, limit)).fetchall()
    for table in ("first_checks", "outside_edits"):
        db.executemany(f"DELETE FROM {table} WHERE session = ?", [(row["session"],) for row in gone])
