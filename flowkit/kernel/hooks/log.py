"""What hooks have already done with texts that are not registered, so that they do it only once."""

from __future__ import annotations

import json
import time
from typing import Any, Iterable, Literal, Mapping

from ..schema import json_text
from ..sessions.store import Area, Store

# A hook operation ran for the text, failed on it, or wrote the text itself.
Outcome = Literal["ran", "failed", "made"]
_FORGET_SECONDS = 180 * 24 * 3600
_TABLES = Area("hooks", ((
    """CREATE TABLE hook_texts (
        instance TEXT NOT NULL, path TEXT NOT NULL, digest TEXT NOT NULL, outcome TEXT NOT NULL,
        at REAL NOT NULL, PRIMARY KEY(instance, path)) WITHOUT ROWID""",
), (
    """CREATE TABLE hook_results (
        seq INTEGER PRIMARY KEY AUTOINCREMENT, instance TEXT NOT NULL, effect TEXT NOT NULL, at REAL NOT NULL)""",
)))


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

    def keep(self, instance: str, effect: Mapping[str, Any]) -> None:
        """Keep what an operation gave until somebody was shown it: it does not run again for the same text."""
        now = time.time()
        with self._store.transaction(_TABLES) as db:
            db.execute("INSERT INTO hook_results (instance, effect, at) VALUES (?, ?, ?)",
                       (instance, json_text(effect), now))
            db.execute("DELETE FROM hook_results WHERE at < ?", (now - _FORGET_SECONDS,))

    def kept(self, instances: Mapping[str, str]) -> dict[int, dict[str, Any]]:
        """Return the effects nobody was shown yet, by number. ``instances`` maps folders to addresses."""
        with self._store.transaction(_TABLES, write=False) as db:
            rows = db.execute("SELECT seq, instance, effect FROM hook_results ORDER BY seq").fetchall()
        return {row["seq"]: {**json.loads(row["effect"]), "instance": instances[row["instance"]]} for row in rows
                if row["instance"] in instances}

    def shown(self, effects: Iterable[int]) -> None:
        """Drop effects that were given out."""
        with self._store.transaction(_TABLES) as db:
            db.executemany("DELETE FROM hook_results WHERE seq = ?", [(seq,) for seq in effects])

    def forget(self, instance: str, path: str) -> None:
        """Start anew with a file, because its text was registered."""
        with self._store.transaction(_TABLES) as db:
            db.execute("DELETE FROM hook_texts WHERE instance=? AND path=?", (instance, path))
