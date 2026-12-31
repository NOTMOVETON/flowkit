"""What hooks have already done with texts that are not registered, so that they do it only once."""

from __future__ import annotations

import time
from typing import Literal

from ..sessions.store import Area, Store

# A hook operation ran for the text, failed on it, or wrote the text itself.
Outcome = Literal["ran", "failed", "made"]
_FORGET_SECONDS = 180 * 24 * 3600
_TABLES = Area("hooks", ((
    """CREATE TABLE hook_texts (
        instance TEXT NOT NULL, path TEXT NOT NULL, digest TEXT NOT NULL, outcome TEXT NOT NULL,
        at REAL NOT NULL, PRIMARY KEY(instance, path)) WITHOUT ROWID""",
),))


class HookLog:
    """The last text of each file that a hook dealt with. Instances are told apart by their folder."""

    def __init__(self, store: Store) -> None:
        self._store = store

    def outcome(self, instance: str, path: str, digest: str) -> Outcome | None:
        """Return what happened to exactly this text of a file."""
        with self._store.transaction(_TABLES, write=False) as db:
            row = db.execute("SELECT outcome FROM hook_texts WHERE instance=? AND path=? AND digest=?",
                             (instance, path, digest)).fetchone()
        return row["outcome"] if row else None

    def record(self, instance: str, path: str, digest: str, outcome: Outcome) -> None:
        """Remember what happened to the text a file has now."""
        now = time.time()
        with self._store.transaction(_TABLES) as db:
            db.execute("INSERT OR REPLACE INTO hook_texts VALUES (?, ?, ?, ?, ?)",
                       (instance, path, digest, outcome, now))
            db.execute("DELETE FROM hook_texts WHERE at < ?", (now - _FORGET_SECONDS,))

    def forget(self, instance: str, path: str) -> None:
        """Start anew with a file, because its text was registered."""
        with self._store.transaction(_TABLES) as db:
            db.execute("DELETE FROM hook_texts WHERE instance=? AND path=?", (instance, path))
