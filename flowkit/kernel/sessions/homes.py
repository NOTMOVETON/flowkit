"""Recognize an instance whose folder was moved, so that what is remembered about it goes along.

Bindings, marks, notices and events are kept by the folder of their instance. A move is not reported to
FlowKit, and the files of the project do not record it. Therefore this area remembers which notes each folder
had. A folder whose notes are not those it had is taken for a moved one only if exactly one folder that has no
instance any more had the same notes with the same registered texts and the same extension.
"""

from __future__ import annotations

from hashlib import sha256
import os
from typing import TYPE_CHECKING, Sequence

from ..io.store import Area
from ..project.instance import INSTANCE_FILE
from ..project.tree import Instance
from ..schema import json_text
from ..storage.api import Change, InstanceMap

if TYPE_CHECKING:
    from ..api import Kernel

_TABLES = Area("homes", ((
    """CREATE TABLE homes (
        instance TEXT PRIMARY KEY, address TEXT NOT NULL, extension TEXT NOT NULL, notes TEXT NOT NULL)
        WITHOUT ROWID""",
),))


def _fingerprint(content: InstanceMap) -> str:
    """Stand for the notes of an instance with their registered texts; empty when it has none."""
    notes = {entry.id: entry.digest for entry in content.files.values()}
    return sha256(json_text(dict(sorted(notes.items()))).encode("utf-8")).hexdigest() if notes else ""


def settle_home(kernel: Kernel, instance: Instance, content: InstanceMap) -> str | None:
    """Remember the notes of a folder. If the instance was moved there, let what is kept for it follow.

    Return the address it had then. The caller holds the project lock.
    """
    now = (instance.address, instance.extension.id, _fingerprint(content))
    with kernel.database.transaction(_TABLES, write=False) as db:
        known = db.execute("SELECT address, extension, notes FROM homes WHERE instance = ?",
                           (instance.path,)).fetchone()
        if known is not None and tuple(known) == now:
            return None
        same = [] if not now[2] or (known is not None and known["notes"] == now[2]) else db.execute(
            "SELECT instance, address FROM homes WHERE extension = ? AND notes = ? AND instance != ?",
            (*now[1:], instance.path)).fetchall()
    gone = [row for row in same if not os.path.lexists(kernel.root / row["instance"] / INSTANCE_FILE)]
    former = gone[0] if len(gone) == 1 else None
    if former is not None:
        for observer in kernel.folder_observers:
            observer(former["instance"], instance.path)
    with kernel.database.transaction(_TABLES) as db:
        db.execute("INSERT OR REPLACE INTO homes VALUES (?, ?, ?, ?)", (instance.path, *now))
        if former is not None:
            db.execute("DELETE FROM homes WHERE instance = ?", (former["instance"],))
    return former["address"] if former is not None else None


def update_homes(kernel: Kernel, changes: Sequence[Change]) -> None:
    """Take in registered changes. A folder that was never looked at stays unknown, because it may have been moved."""
    latest = {change.instance.path: change.map for change in changes if change.event != "found"}
    if latest and kernel.database.exists:
        with kernel.database.transaction(_TABLES) as db:
            db.executemany("UPDATE homes SET notes = ? WHERE instance = ?",
                           [(_fingerprint(content), path) for path, content in latest.items()])
