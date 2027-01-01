"""Notices for instances whose notes rely on a note that got a new edition."""

from __future__ import annotations

from collections import Counter, defaultdict
import json
import sqlite3
import time
from typing import Any, Iterator, Mapping, Sequence

from ..io.store import Area, Store
from ..project.tree import Instance, Project
from ..schema import json_text
from ..storage.api import Change, Name, Ref

_TABLES = Area("notices", ((
    """CREATE TABLE notices (
        instance TEXT NOT NULL, owner TEXT NOT NULL, target TEXT NOT NULL,
        since INTEGER NOT NULL, edition INTEGER NOT NULL, notes TEXT NOT NULL, at REAL NOT NULL,
        PRIMARY KEY(instance, owner, target)) WITHOUT ROWID""",
), (
    # The addresses tell which instance a folder was after it has been moved.
    "ALTER TABLE notices ADD COLUMN instance_address TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE notices ADD COLUMN owner_address TEXT NOT NULL DEFAULT ''",
)))
_INSERT = "INSERT OR REPLACE INTO notices VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"


class Notices:
    """The notices of a project, one for each changed note and instance until it is acknowledged.

    Instances are told apart by their folder, because an address changes when folders are nested.
    """

    def __init__(self, store: Store) -> None:
        self._store = store

    def add(self, changes: Sequence[Change]) -> None:
        """Tell the instances of all dependents about new editions. Several editions make one notice."""
        now = time.time()
        rows = [row for change in changes if change.grown for row in _rows(change, now)]
        if rows:
            with self._store.transaction(_TABLES) as db:
                db.executemany("""INSERT INTO notices VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                                  ON CONFLICT(instance, owner, target) DO UPDATE
                                  SET edition=excluded.edition, notes=excluded.notes, at=excluded.at,
                                      instance_address=excluded.instance_address,
                                      owner_address=excluded.owner_address""", rows)

    def rename(self, project: Project, names: Mapping[Name, Name]) -> None:
        """Let notices follow notes that got another address or id, whether they changed or rely on others."""
        if not self._store.exists:
            return
        folders = {address: folder for folder, address in project.addresses.items()}
        with self._store.transaction(_TABLES) as db:
            for row in db.execute("SELECT * FROM notices ORDER BY at").fetchall():
                at = project.addresses.get(row["instance"], row["instance_address"])
                owner = project.addresses.get(row["owner"], row["owner_address"])
                changed = names.get((owner, row["target"]), (owner, row["target"]))
                relying = defaultdict(list)
                for item in json.loads(row["notes"]):
                    address, note = names.get((at, item["note"]), (at, item["note"]))
                    relying[address].append({**item, "note": note})
                if changed == (owner, row["target"]) and dict(relying) == {at: json.loads(row["notes"])}:
                    continue
                db.execute("DELETE FROM notices WHERE instance=? AND owner=? AND target=?",
                           (row["instance"], row["owner"], row["target"]))
                place = folders.get(changed[0], row["owner"])
                for address, notes in relying.items():
                    _join(db, (folders.get(address, row["instance"]), place, changed[1], row["since"], row["edition"],
                               notes, row["at"], address, changed[0]))

    def move_folder(self, old: str, new: str) -> None:
        """Let the notices for an instance and about its notes follow its folder."""
        self._store.rename(_TABLES, {"notices": ["instance", "owner"]}, old, new)

    def pending(self, project: Project, instance: Instance) -> list[dict[str, Any]]:
        """List the notices of an instance, oldest first."""
        if not self._store.exists:
            return []
        with self._store.transaction(_TABLES, write=False) as db:
            return _listed(db, project, instance)

    def acknowledge(self, project: Project, instance: Instance) -> list[dict[str, Any]]:
        """Forget the notices of an instance and return them, so that none disappears unseen.

        Those about notes of disconnected instances are not listed, so they stay until these are connected again.
        """
        with self._store.transaction(_TABLES) as db:
            listed = _listed(db, project, instance)
            db.executemany("DELETE FROM notices WHERE instance=? AND owner=?",
                           [(instance.path, owner) for owner in project.addresses])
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


def _rows(change: Change, now: float) -> Iterator[tuple[Any, ...]]:
    """Make the notices about one new edition, one for each instance that relies on the note."""
    assert change.previous is not None
    relying = defaultdict(list)
    for item in change.dependents:
        relying[item.folder, item.address].append({"note": item.id, "relation": item.relation,
                                                   **({"pinned": item.edition} if item.edition else {})})
    for (folder, address), notes in relying.items():
        yield (folder, change.instance.path, change.entry.id, change.previous.edition, change.entry.edition,
               json_text(notes), now, address, change.instance.address)


def _join(db: sqlite3.Connection, row: tuple[Any, ...]) -> None:
    """Write a notice that was renamed, together with one that is there under its new name already."""
    instance, owner, target, since, edition, notes, at, *addresses = row
    present = db.execute("SELECT * FROM notices WHERE instance=? AND owner=? AND target=?",
                         (instance, owner, target)).fetchone()
    if present is not None:
        since, edition = min(since, present["since"]), max(edition, present["edition"])
        known = json.loads(present["notes"])
        notes, at = known + [item for item in notes if item not in known], max(at, present["at"])
    db.execute(_INSERT, (instance, owner, target, since, edition, json_text(notes), at, *addresses))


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
