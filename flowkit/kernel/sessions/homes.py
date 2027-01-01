"""Recognize an instance whose folder was moved so that its machine-local memory follows."""

from __future__ import annotations

from hashlib import sha256
import os
from sqlite3 import Row
from typing import TYPE_CHECKING, Mapping, Sequence

from ..errors import KernelError
from ..io.files import checked_path
from ..io.store import Area, Store
from ..project.instance import INSTANCE_FILE
from ..project.tree import Instance, Project
from ..schema import json_text
from ..storage.api import InstanceMap

if TYPE_CHECKING:
    from ..api import Kernel

_TABLES = Area("homes", ((
    """CREATE TABLE homes (
        instance TEXT PRIMARY KEY, address TEXT NOT NULL, extension TEXT NOT NULL, notes TEXT NOT NULL)
        WITHOUT ROWID""",
), (
    "ALTER TABLE homes ADD COLUMN stamp TEXT NOT NULL DEFAULT ''",
)))


def _fingerprint(content: InstanceMap) -> str:
    """Stand for the notes of an instance with their registered texts; empty when it has none."""
    notes = {entry.id: entry.digest for entry in content.files.values()}
    return sha256(json_text(dict(sorted(notes.items()))).encode("utf-8")).hexdigest() if notes else ""


def _stamp(instance: Instance) -> str:
    """Identify a directory and an unchanged instance file on the same filesystem."""
    try:
        file = checked_path(instance.folder / INSTANCE_FILE, directory=False)
        folder_stat = instance.folder.lstat()
        file_stat = file.lstat()
    except (KernelError, OSError):
        return ""
    # A parent directory can be renamed without touching the file's ctime. Recreating the file
    # changes it even if the filesystem reuses both inode numbers.
    return f"{folder_stat.st_dev}:{folder_stat.st_ino}:{file_stat.st_dev}:{file_stat.st_ino}:{file_stat.st_ctime_ns}"


def settle_home(kernel: Kernel, instance: Instance, content: InstanceMap) -> str | None:
    """Remember the folder and let the memory of a recognized move follow it.

    Return the former address. The caller holds the project lock.
    """
    now = (instance.address, instance.extension.id, _fingerprint(content), _stamp(instance))
    with kernel.database.transaction(_TABLES, write=False) as db:
        known = db.execute("SELECT address, extension, notes, stamp FROM homes WHERE instance = ?",
                           (instance.path,)).fetchone()
        if known is not None and tuple(known) == now:
            return None
        same = db.execute(
            "SELECT instance, address, notes, stamp FROM homes WHERE extension = ? AND instance != ? "
            "AND ((notes != '' AND notes = ?) OR (stamp != '' AND stamp = ?))",
            (now[1], instance.path, *now[2:])).fetchall()
    former = _former(kernel, known, same, now[2], now[3])
    if former is not None:
        for observer in kernel.folder_observers:
            observer(former["instance"], instance.path)
    with kernel.database.transaction(_TABLES) as db:
        db.execute("INSERT OR REPLACE INTO homes VALUES (?, ?, ?, ?, ?)", (instance.path, *now))
        if former is not None:
            db.execute("DELETE FROM homes WHERE instance = ?", (former["instance"],))
    return former["address"] if former is not None else None


def _former(kernel: Kernel, known: Row | None, same: Sequence[Row], notes: str, stamp: str) -> Row | None:
    """Choose one vanished folder, preferring filesystem identity to a match of the map."""
    if stamp and known is not None and known["stamp"] == stamp:
        return None  # The old folder is still at this path, even if its map changed.
    gone = [row for row in same if not os.path.lexists(kernel.root / row["instance"] / INSTANCE_FILE)]
    matching = [row for row in gone if stamp and row["stamp"] == stamp]
    if not matching and notes and (known is None or known["notes"] != notes):
        matching = [row for row in gone if row["notes"] == notes]
    return matching[0] if len(matching) == 1 else None


def update_homes(project: Project, maps: Mapping[str, InstanceMap]) -> None:
    """Refresh the maps of known folders under the same lock as the write, including both sides of a transfer."""
    store = Store(project.root)
    if not store.exists:
        return
    try:
        with store.transaction(_TABLES) as db:
            db.executemany("UPDATE homes SET address = ?, notes = ? WHERE instance = ? AND extension = ?",
                           [(address, _fingerprint(content), instance.path, instance.extension.id)
                            for address, content in maps.items()
                            if (instance := project.instances.get(address)) is not None])
    except KernelError:
        pass  # The maps have already been written. The next check can refresh the local record.
