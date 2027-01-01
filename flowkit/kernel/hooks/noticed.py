"""Texts of files that were reported before anybody registered them, so that each is reported once."""

from __future__ import annotations

import time
from typing import Collection

from ..io.store import Area, Store

_FORGET_SECONDS = 180 * 24 * 3600
_TABLES = Area("noticed", ((
    """CREATE TABLE noticed_files (
        instance TEXT NOT NULL, path TEXT NOT NULL, digest TEXT NOT NULL, at REAL NOT NULL,
        PRIMARY KEY(instance, path)) WITHOUT ROWID""",
),))


class Noticed:
    """The last reported text of each file. Instances are told apart by their folder."""

    def __init__(self, store: Store) -> None:
        self._store = store

    def first(self, instance: str, path: str, digest: str) -> bool:
        """Remember a text; return whether it was not the one reported last."""
        now = time.time()
        with self._store.transaction(_TABLES) as db:
            known = db.execute("SELECT digest FROM noticed_files WHERE instance = ? AND path = ?",
                               (instance, path)).fetchone()
            db.execute("INSERT OR REPLACE INTO noticed_files VALUES (?, ?, ?, ?)", (instance, path, digest, now))
            db.execute("DELETE FROM noticed_files WHERE at < ?", (now - _FORGET_SECONDS,))
        return known is None or known["digest"] != digest

    def take(self, instance: str, path: str) -> str | None:
        """Forget a file, because it is registered now; return the text that was reported, if any."""
        if not self._store.exists:
            return None
        with self._store.transaction(_TABLES) as db:
            known = db.execute("SELECT digest FROM noticed_files WHERE instance = ? AND path = ?",
                               (instance, path)).fetchone()
            db.execute("DELETE FROM noticed_files WHERE instance = ? AND path = ?", (instance, path))
        return known["digest"] if known else None

    def paths(self, instance: str) -> set[str]:
        """Return the files of an instance that were reported."""
        with self._store.transaction(_TABLES, write=False) as db:
            rows = db.execute("SELECT path FROM noticed_files WHERE instance = ?", (instance,)).fetchall()
        return {row["path"] for row in rows}

    def move_folder(self, old: str, new: str) -> None:
        """Let the reported files of an instance follow its folder."""
        self._store.rename(_TABLES, {"noticed_files": ["instance"]}, old, new)

    def forget(self, instance: str, paths: Collection[str]) -> None:
        """Forget files that are gone, so that a later one with the same name is new again."""
        with self._store.transaction(_TABLES) as db:
            db.executemany("DELETE FROM noticed_files WHERE instance = ? AND path = ?",
                           [(instance, path) for path in paths])
