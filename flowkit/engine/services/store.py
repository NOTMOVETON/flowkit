"""Transactional storage shared by local FlowKit services."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import stat
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from uuid import uuid4

from ..files import dump_yaml, ensure_dir, load_yaml
from ..model import EngineError

_DATABASE = "store.sqlite3"
_APPLICATION = 0x464B4954  # FKIT
_SCHEMA_VERSION = 1
_SCHEMA = (
    """CREATE TABLE pending (
        seq INTEGER PRIMARY KEY AUTOINCREMENT, token TEXT NOT NULL UNIQUE,
        session TEXT NOT NULL, payload TEXT NOT NULL)""",
    "CREATE INDEX pending_session ON pending(session, seq)",
    """CREATE TABLE delivered (
        session TEXT NOT NULL, scope TEXT NOT NULL, digest TEXT NOT NULL,
        seq INTEGER NOT NULL, PRIMARY KEY(session, scope))""",
    """CREATE TABLE assignments (
        id TEXT PRIMARY KEY, owner_session TEXT NOT NULL, session TEXT NOT NULL,
        parent_id TEXT REFERENCES assignments(id), payload TEXT NOT NULL)""",
    "CREATE INDEX assignment_owner ON assignments(owner_session)",
    "CREATE INDEX assignment_executor ON assignments(session)",
    "CREATE INDEX assignment_parent ON assignments(parent_id)",
    """CREATE TABLE attachments (
        assignment_id TEXT NOT NULL, pointer TEXT NOT NULL,
        kind TEXT NOT NULL, path TEXT NOT NULL, content TEXT,
        PRIMARY KEY(assignment_id, pointer))""",
    """CREATE TABLE states (
        instance TEXT PRIMARY KEY, package_id TEXT NOT NULL,
        revision INTEGER NOT NULL CHECK(revision >= 0), payload TEXT NOT NULL)""",
    """CREATE TABLE receipts (
        namespace TEXT NOT NULL, request_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
        original_call TEXT NOT NULL, payload TEXT NOT NULL,
        PRIMARY KEY(namespace, request_id))""",
)


def _path(root: Path) -> Path:
    """Check every SQLite file, including sidecars used for recovery."""
    folder = ensure_dir(root, ".flowkit/engine")
    path = folder / _DATABASE
    for suffix in ("-journal", "-wal", "-shm", ""):
        try:
            item = (folder / (_DATABASE + suffix)).lstat()
        except FileNotFoundError:
            if suffix:
                continue
            # Opening and closing a second descriptor on an existing database
            # would release SQLite's POSIX locks held by other threads.
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW, 0o600)
            except FileExistsError:
                item = path.lstat()
            else:
                os.close(fd)
                break
        if not stat.S_ISREG(item.st_mode) or item.st_nlink != 1:
            raise EngineError("unsafe_storage", "Storage requires private regular files.")
    return path


def _initialize(db: sqlite3.Connection) -> None:
    version = db.execute("PRAGMA user_version").fetchone()[0]
    application = db.execute("PRAGMA application_id").fetchone()[0]
    if application == _APPLICATION and version == _SCHEMA_VERSION:
        return
    if application or version or db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
        raise EngineError("incompatible_store", "The project store has an unsupported format.")
    for command in _SCHEMA:
        db.execute(command)
    db.execute(f"PRAGMA application_id = {_APPLICATION}")
    db.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")


@contextmanager
def transaction(root: Path, *, write: bool = True) -> Iterator[sqlite3.Connection]:
    """Make state changes and their related receipts visible in one commit."""
    db = None
    try:
        path = _path(root)
        db = sqlite3.connect(path, isolation_level=None, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema = OFF")
        db.execute("PRAGMA foreign_keys = ON")
        if write or db.execute("PRAGMA user_version").fetchone()[0] == 0:
            # The first readers and writers race through this same initialization path.
            db.execute("BEGIN IMMEDIATE")
            _initialize(db)
            if not write:
                db.commit()
        if not write:
            db.execute("PRAGMA query_only = ON")
            db.execute("BEGIN")
            _initialize(db)
        yield db
        db.commit()
    except sqlite3.OperationalError as exc:
        if "locked" in str(exc) or "busy" in str(exc):
            raise EngineError("store_busy", "The project store is busy. Retry the same request.") from exc
        raise EngineError("storage_error", "Could not complete the project transaction.") from exc
    except (OSError, sqlite3.Error) as exc:
        raise EngineError("storage_error", "Could not access the project store.") from exc
    finally:
        if db is not None:
            # Closing without a commit rolls back any failed transaction.
            db.close()


def validate_session(session_id: str) -> None:
    if (
        not isinstance(session_id, str)
        or not 1 <= len(session_id) <= 256
        or not session_id.isprintable()
        or any(c.isspace() for c in session_id)
    ):
        raise EngineError("invalid_session", "Supply a visible session key of 1 to 256 characters.")


def check_request(request_id: str, expected_revision: int | None = None) -> None:
    if (
        not isinstance(request_id, str)
        or not request_id.strip()
        or not request_id.isprintable()
        or len(request_id) > 256
    ):
        raise EngineError("invalid_request_id", "Supply a nonblank request ID of up to 256 characters.")
    if expected_revision is not None and (type(expected_revision) is not int or expected_revision < 0):
        raise EngineError("invalid_revision", "The expected revision must be a nonnegative integer.")


def digest(value: object) -> str:
    """Compare structured request effects independently of mapping order."""
    try:
        text = json.dumps(
            value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        )
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
    except (TypeError, ValueError, RecursionError) as exc:
        raise EngineError("invalid_value", "Use finite JSON-compatible values.") from exc


def serialize(data: dict) -> str:
    return dump_yaml(data)


def deserialize(text: str) -> dict:
    try:
        return load_yaml(text)
    except EngineError as exc:
        raise EngineError("storage_error", "The saved record is unreadable.") from exc


def replay(
    db: sqlite3.Connection, namespace: str, request_id: str, fingerprint: str
) -> tuple[str, dict] | None:
    row = db.execute(
        "SELECT fingerprint, original_call, payload FROM receipts WHERE namespace=? AND request_id=?",
        (namespace, request_id),
    ).fetchone()
    if row is None:
        return None
    if row["fingerprint"] != fingerprint:
        raise EngineError("request_id_conflict", "This request ID already identifies a different change.")
    return row["original_call"], deserialize(row["payload"])


def save_receipt(
    db: sqlite3.Connection, namespace: str, request_id: str, fingerprint: str, result: dict
) -> str:
    call_id = uuid4().hex
    db.execute(
        """INSERT INTO receipts (namespace, request_id, fingerprint, original_call, payload)
           VALUES (?, ?, ?, ?, ?)""",
        (namespace, request_id, fingerprint, call_id, serialize(result)),
    )
    return call_id
