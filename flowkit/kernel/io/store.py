"""The machine-local database of one project, shared by independent areas.

Every area declares its own tables as an :class:`Area` and names it when it opens a
transaction. The store creates or upgrades the tables of that area on first use, so an area is
added without changing this module or the tables of other areas.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import sqlite3
import stat
from typing import Collection, Iterator, Mapping

from ..errors import KernelError
from .files import ensure_dir, lock

_FOLDER = ".flowkit"
_DATABASE = "store.sqlite3"
_LOCK = f"{_FOLDER}/store.lock"
_APPLICATION = 0x464B4B32  # FKK2
_BUSY_SECONDS = 15


@dataclass(frozen=True)
class Area:
    """The tables of one area.

    ``migrations`` is an append-only history: each item is the list of SQL statements that turns
    the previous version into the next one. Never change an item that was released.
    """

    name: str
    migrations: tuple[tuple[str, ...], ...]


def session_key(value: object) -> str:
    """Require the key of a session: 1 to 256 printable characters without whitespace."""
    if (not isinstance(value, str) or not 1 <= len(value) <= 256 or not value.isprintable()
            or any(char.isspace() for char in value)):
        raise KernelError("invalid_session", "Supply a session key of 1 to 256 visible characters.")
    return value


class Store:
    """Transactions on ``.flowkit/store.sqlite3``; safe for parallel processes and threads."""

    def __init__(self, root: Path) -> None:
        self.root = root

    @property
    def exists(self) -> bool:
        """Tell whether anything was stored yet. Reading creates the database, this does not."""
        return os.path.lexists(self.root / _FOLDER / _DATABASE)

    @contextmanager
    def transaction(self, *areas: Area, write: bool = True) -> Iterator[sqlite3.Connection]:
        """Open one transaction that may use the tables of ``areas``.

        It commits when the block ends and rolls back when the block raises. Without ``write``
        the block sees one consistent snapshot and cannot change anything.
        """
        db = None
        try:
            db = self._connect()
            if write or not all(_is_current(db, area) for area in areas):
                db.execute("BEGIN IMMEDIATE")
                for area in areas:
                    _migrate(db, area)
                if not write:
                    db.commit()
            if not write:
                db.execute("PRAGMA query_only = ON")
                db.execute("BEGIN")
            yield db
            db.commit()
        except sqlite3.OperationalError as exc:
            if "locked" in str(exc) or "busy" in str(exc):
                raise KernelError("store_busy", "The project database is busy. Repeat the same request.") from exc
            raise KernelError("store_error", "Could not complete a transaction of the project database.") from exc
        except sqlite3.Error as exc:
            raise KernelError("store_error", "Could not use the project database.") from exc
        finally:
            if db is not None:
                # Closing without a commit rolls back.
                db.close()

    def rename(self, area: Area, columns: Mapping[str, Collection[str]], old: str, new: str) -> None:
        """Replace a value, such as the path of a folder, in these columns of the tables of an area.

        A renamed row takes the place of one that is there under its new key already.
        """
        if not self.exists:
            return
        with self.transaction(area) as db:
            for table, names in columns.items():
                for name in names:
                    db.execute(f"UPDATE OR REPLACE {table} SET {name} = ? WHERE {name} = ?", (new, old))

    def _connect(self) -> sqlite3.Connection:
        path = self._path()
        db = _open(path)
        try:
            if _application(db) == _APPLICATION:
                return db
        except BaseException:
            db.close()
            raise
        db.close()
        # Switching to WAL is not covered by SQLite's own waiting, so only one process does it.
        with lock(self.root, _LOCK):
            db = _open(path)
            try:
                _initialize(db)
            except BaseException:
                db.close()
                raise
            return db

    def _path(self) -> Path:
        """Return the database path after checking it and the files SQLite keeps next to it."""
        folder = ensure_dir(self.root, _FOLDER)
        path = folder / _DATABASE
        for suffix in ("-journal", "-wal", "-shm", ""):
            try:
                item = (folder / (_DATABASE + suffix)).lstat()
            except FileNotFoundError:
                if suffix:
                    continue
                # Create the file privately. An existing one must not be opened here: closing a
                # second descriptor would release the locks other threads hold through SQLite.
                try:
                    os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW, 0o600))
                except FileExistsError:
                    pass
                item = path.lstat()
            # A file that SQLite is just deleting has no link left.
            if not stat.S_ISREG(item.st_mode) or item.st_nlink > 1:
                raise KernelError("unsafe_store", "The project database must consist of private regular files.",
                                  path=str(path) + suffix)
        return path


def _open(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, isolation_level=None, timeout=_BUSY_SECONDS)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA trusted_schema = OFF")
    db.execute("PRAGMA foreign_keys = ON")
    return db


def _application(db: sqlite3.Connection) -> int:
    return db.execute("PRAGMA application_id").fetchone()[0]


def _initialize(db: sqlite3.Connection) -> None:
    if _application(db) == _APPLICATION:
        return
    if _application(db) or db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
        raise KernelError("incompatible_store", "The project database belongs to another program.")
    db.execute("PRAGMA journal_mode = WAL")
    db.execute("BEGIN IMMEDIATE")
    db.execute("CREATE TABLE areas (name TEXT PRIMARY KEY, version INTEGER NOT NULL)")
    db.execute(f"PRAGMA application_id = {_APPLICATION}")
    db.commit()


def _version(db: sqlite3.Connection, area: Area) -> int:
    row = db.execute("SELECT version FROM areas WHERE name=?", (area.name,)).fetchone()
    version = row["version"] if row else 0
    if version > len(area.migrations):
        raise KernelError("incompatible_store", f"A newer FlowKit has changed the {area.name} tables of the project "
                          "database. Update FlowKit.", area=area.name)
    return version


def _is_current(db: sqlite3.Connection, area: Area) -> bool:
    return _version(db, area) == len(area.migrations)


def _migrate(db: sqlite3.Connection, area: Area) -> None:
    if _is_current(db, area):
        return
    for statements in area.migrations[_version(db, area):]:
        for statement in statements:
            db.execute(statement)
    db.execute("INSERT OR REPLACE INTO areas VALUES (?, ?)", (area.name, len(area.migrations)))
