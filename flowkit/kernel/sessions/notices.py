"""Notices for instances whose notes rely on a note that got a new edition."""

from __future__ import annotations

from collections import Counter, defaultdict
import json
import sqlite3
import time
from typing import Any

from ..project.tree import Instance, Project
from ..schema import json_text
from ..storage.refs import Ref
from ..storage.service import Change
from .store import Area, Store

_TABLES = Area("notices", ((
    """CREATE TABLE notices (
        instance TEXT NOT NULL, owner TEXT NOT NULL, target TEXT NOT NULL,
        since INTEGER NOT NULL, edition INTEGER NOT NULL, notes TEXT NOT NULL, at REAL NOT NULL,
        PRIMARY KEY(instance, owner, target)) WITHOUT ROWID""",
),))


class Notices:
    """The notices of a project, one for each changed note and instance until it is acknowledged.

    Instances are told apart by their folder, because an address changes when folders are nested.
    """

    def __init__(self, store: Store) -> None:
        self._store = store

    def add(self, change: Change) -> None:
        """Tell the instances of all dependents about a new edition. Several editions make one notice."""
        if not change.grown or not change.dependents:
            return
        assert change.previous is not None
        relying = defaultdict(list)
        for item in change.dependents:
            relying[item.folder].append({"note": item.id, "relation": item.relation,
                                         **({"pinned": item.edition} if item.edition else {})})
        now = time.time()
        with self._store.transaction(_TABLES) as db:
            db.executemany("""INSERT INTO notices VALUES (?, ?, ?, ?, ?, ?, ?)
                              ON CONFLICT(instance, owner, target) DO UPDATE
                              SET edition=excluded.edition, notes=excluded.notes, at=excluded.at""",
                           [(folder, change.instance.path, change.entry.id, change.previous.edition,
                             change.entry.edition, json_text(notes), now) for folder, notes in relying.items()])

    def pending(self, project: Project, instance: Instance) -> list[dict[str, Any]]:
        """List the notices of an instance, oldest first."""
        if not self._store.exists:
            return []
        with self._store.transaction(_TABLES, write=False) as db:
            return _listed(db, project, instance)

    def acknowledge(self, project: Project, instance: Instance) -> list[dict[str, Any]]:
        """Forget the notices of an instance and return them, so that none disappears unseen."""
        with self._store.transaction(_TABLES) as db:
            listed = _listed(db, project, instance)
            db.execute("DELETE FROM notices WHERE instance=?", (instance.path,))
        return listed

    def counts(self, project: Project) -> dict[str, int]:
        """Count the notices of every instance that has some, by address."""
        if not self._store.exists:
            return {}
        with self._store.transaction(_TABLES, write=False) as db:
            rows = db.execute("SELECT instance, owner FROM notices").fetchall()
        connected = project.addresses
        found = Counter(row["instance"] for row in rows if row["owner"] in connected)
        return {address: found[instance.path] for address, instance in project.instances.items()
                if found[instance.path]}


def _listed(db: sqlite3.Connection, project: Project, instance: Instance) -> list[dict[str, Any]]:
    """Describe notices as seen from their instance. A note of a disconnected instance has no address."""
    rows = db.execute("SELECT * FROM notices WHERE instance=? ORDER BY at, owner, target", (instance.path,))
    addresses = project.addresses
    result = []
    for row in rows:
        if row["owner"] in addresses:
            target = str(Ref(row["target"], addresses[row["owner"]]).seen_from(instance.address))
            notes = json.loads(row["notes"])
            names = ", ".join(dict.fromkeys(f"`{item['note']}`" for item in notes))
            text = f"`{target}` changed, edition {row['since']} → {row['edition']}; {names} " \
                   f"{'rely' if len({item['note'] for item in notes}) > 1 else 'relies'} on it"
            result.append({"target": target, "from": row["since"], "to": row["edition"], "notes": notes,
                           "text": text})
    return result
