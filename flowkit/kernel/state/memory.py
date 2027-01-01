"""What sessions have seen of the state, and which works they have open."""

from __future__ import annotations

from hashlib import sha256
import json
import sqlite3
import time
from typing import Any, Iterator, Mapping

from ..io.store import Area, Store, session_key
from .ops import FieldPath, differences, identity
from .parts import Part

RECENT_SECONDS = 12 * 3600
_FORGET_SECONDS = 30 * 24 * 3600
_TABLES = Area("state", ((
    """CREATE TABLE seen (
        session TEXT NOT NULL, instance TEXT NOT NULL, part TEXT NOT NULL, path TEXT NOT NULL,
        digest TEXT NOT NULL, at REAL NOT NULL, PRIMARY KEY(session, instance, part, path)) WITHOUT ROWID""",
    "CREATE INDEX seen_at ON seen(at)",
    """CREATE TABLE presence (
        instance TEXT NOT NULL, work TEXT NOT NULL, session TEXT NOT NULL, at REAL NOT NULL,
        PRIMARY KEY(instance, work, session)) WITHOUT ROWID""",
), (
    "DROP TABLE presence",
    """CREATE TABLE presence (
        instance TEXT NOT NULL, part TEXT NOT NULL, work TEXT NOT NULL, session TEXT NOT NULL, at REAL NOT NULL,
        PRIMARY KEY(instance, part, work, session)) WITHOUT ROWID""",
)))


def _leaves(value: Any, path: FieldPath) -> Iterator[tuple[FieldPath, str]]:
    """Split a value into the fields that can change independently, each with a digest."""
    if isinstance(value, dict) and value:
        for name, child in value.items():
            yield from _leaves(child, (*path, name))
    elif value is not None:
        yield path, sha256(identity(value).encode("utf-8")).hexdigest()


class Memory:
    """The memory of one session about the state; without a session nothing is remembered.

    Instances are told apart by their folder, because an address changes when folders are nested.
    """

    def __init__(self, store: Store, session: str | None) -> None:
        self._store = store
        self._session = session_key(session) if session is not None else None

    def show(self, part: Part, values: Mapping[FieldPath, Any]) -> None:
        """Remember that the session was shown, or has written, these parts of the content."""
        if self._session is None or not values:
            return
        now = time.time()
        owner = (self._session, part.instance.path, part.name)
        with self._store.transaction(_TABLES) as db:
            known = _seen(db, owner)
            for path, value in values.items():
                db.executemany("DELETE FROM seen WHERE session=? AND instance=? AND part=? AND path=?",
                               [(*owner, json.dumps(item)) for item in known if item[:len(path)] == path])
                db.executemany("INSERT OR REPLACE INTO seen VALUES (?, ?, ?, ?, ?, ?)",
                               [(*owner, json.dumps(leaf), digest, now) for leaf, digest in _leaves(value, path)])
            db.execute("DELETE FROM seen WHERE at < ?", (now - _FORGET_SECONDS,))

    def show_changes(self, part: Part, before: dict[str, Any], after: dict[str, Any]) -> None:
        """Remember that the session knows the fields in which two contents differ, and nothing else."""
        self.show(part, differences(before, after))

    def differs(self, part: Part, path: FieldPath, value: Any) -> bool:
        """Tell whether a value is not what the session last saw at this path."""
        if self._session is None:
            return True
        with self._store.transaction(_TABLES, write=False) as db:
            known = _seen(db, (self._session, part.instance.path, part.name))
        return {item: digest for item, digest in known.items() if item[:len(path)] == path} != dict(
            _leaves(value, path))

    def enter(self, part: Part, work: str) -> None:
        """Remember that the session is busy with a work."""
        if self._session is None:
            return
        now = time.time()
        with self._store.transaction(_TABLES) as db:
            db.execute("INSERT OR REPLACE INTO presence VALUES (?, ?, ?, ?, ?)",
                       (part.instance.path, part.name, work, self._session, now))
            db.execute("DELETE FROM presence WHERE at < ?", (now - RECENT_SECONDS,))

    def leave(self, part: Part, work: str) -> None:
        """Forget who was busy with a work that was closed."""
        with self._store.transaction(_TABLES) as db:
            db.execute("DELETE FROM presence WHERE instance=? AND part=? AND work=?",
                       (part.instance.path, part.name, work))

    def elsewhere(self) -> set[tuple[str, str, str]]:
        """Return the works other sessions touched recently, as instance folder, part and name."""
        with self._store.transaction(_TABLES, write=False) as db:
            rows = db.execute("SELECT DISTINCT instance, part, work FROM presence "
                              "WHERE session IS NOT ? AND at >= ?",
                              (self._session, time.time() - RECENT_SECONDS)).fetchall()
        return {(row["instance"], row["part"], row["work"]) for row in rows}


def move_memory(store: Store, old: str, new: str) -> None:
    """Move what sessions saw and which works they have open to a recognized instance folder."""
    store.rename(_TABLES, {"seen": ("instance",), "presence": ("instance",)}, old, new)


def _seen(db: sqlite3.Connection, owner: tuple[str, str, str]) -> dict[FieldPath, str]:
    rows = db.execute("SELECT path, digest FROM seen WHERE session=? AND instance=? AND part=?", owner)
    return {tuple(json.loads(row["path"])): row["digest"] for row in rows}
