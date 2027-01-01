"""The shared part of the index: which documents it has and how they are split.

Everything in ``.flowkit/index`` can be built again from the notes, so a damaged or outdated index
is replaced instead of repaired.
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3
import stat
from typing import Any, Collection, Iterator, Sequence

from ..errors import KernelError
from ..io.files import ensure_dir, lock
from ..io.paths import contains
from .api import Chunk, Document, IndexedDocument, Key

FOLDER = ".flowkit/index"
_DATABASE = "index.sqlite3"
_LOCK = f"{FOLDER}/lock"
_FORMAT = "2"
_TABLES = (
    "CREATE TABLE documents (id INTEGER PRIMARY KEY, source TEXT NOT NULL, address TEXT NOT NULL, name TEXT NOT NULL, "
    "path TEXT NOT NULL, type TEXT NOT NULL, folder TEXT NOT NULL, title TEXT NOT NULL, about TEXT, edition INTEGER, "
    "searchable INTEGER NOT NULL, version TEXT NOT NULL, UNIQUE (source, address, name))",
    "CREATE TABLE chunks (id INTEGER PRIMARY KEY AUTOINCREMENT, document INTEGER NOT NULL REFERENCES documents, "
    "heading TEXT NOT NULL, context TEXT NOT NULL, text TEXT NOT NULL, about TEXT NOT NULL, digest TEXT NOT NULL)",
    "CREATE INDEX chunks_by_document ON chunks (document)",
    "CREATE INDEX chunks_by_digest ON chunks (digest)",
)


class Catalogue:
    """Documents and chunks in ``index.sqlite3``. Retrievers keep their tables in the same database."""

    def __init__(self, folder: Path, db: sqlite3.Connection) -> None:
        self.folder = folder
        self.db = db

    @contextmanager
    def writing(self) -> Iterator[None]:
        """Change the index in one transaction. One process writes at a time, the others wait.

        Inside another ``writing`` the changes belong to its transaction.
        """
        if self.db.in_transaction:
            yield
            return
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    @contextmanager
    def reading(self) -> Iterator[None]:
        """See one consistent state of the index during several queries."""
        self.db.execute("BEGIN")
        try:
            yield
        finally:
            self.db.execute("ROLLBACK")

    def versions(self, source: str) -> dict[tuple[str, str], str]:
        """Return the indexed version of every document of a source by address and id."""
        rows = self.db.execute("SELECT address, name, version FROM documents WHERE source = ?", (source,))
        return {(row["address"], row["name"]): row["version"] for row in rows}

    def find(self, key: Key) -> int | None:
        """Return the number of a document in the index."""
        row = self.db.execute("SELECT id FROM documents WHERE source = ? AND address = ? AND name = ?",
                              (key.source, key.address, key.id)).fetchone()
        return row["id"] if row else None

    def version(self, key: Key) -> str | None:
        """Return the indexed version of a document."""
        row = self.db.execute("SELECT version FROM documents WHERE source = ? AND address = ? AND name = ?",
                              (key.source, key.address, key.id)).fetchone()
        return row["version"] if row else None

    def add(self, document: Document, chunks: Sequence[Chunk]) -> IndexedDocument:
        """Add a document that is not in the index."""
        key = document.key
        number = self.db.execute(
            "INSERT INTO documents (source, address, name, path, type, folder, title, about, edition, searchable, "
            "version) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (key.source, key.address, key.id, document.path, document.type, document.folder, document.title,
             document.about, document.edition, document.text is not None, document.version)).lastrowid
        insert = "INSERT INTO chunks (document, heading, context, text, about, digest) VALUES (?, ?, ?, ?, ?, ?)"
        stored = {self.db.execute(insert, (number, chunk.heading, chunk.context, chunk.text,
                                           chunk.about, chunk.digest)).lastrowid: chunk for chunk in chunks}
        return IndexedDocument(number, document, stored)  # type: ignore[arg-type]

    def delete(self, number: int) -> None:
        """Delete a document and its chunks."""
        self.db.execute("DELETE FROM chunks WHERE document = ?", (number,))
        self.db.execute("DELETE FROM documents WHERE id = ?", (number,))

    def select(self, sources: Collection[str], addresses: Collection[str], types: Collection[str] = (),
               folders: Collection[str] = ()) -> set[int]:
        """Return the searchable documents that pass the filters; an empty filter passes everything."""
        rows = self.db.execute("SELECT id, source, address, type, folder FROM documents WHERE searchable")
        return {row["id"] for row in rows
                if row["source"] in sources and row["address"] in addresses and (not types or row["type"] in types)
                and (not folders or any(contains(folder, row["folder"]) for folder in folders))}

    def document(self, number: int) -> dict[str, Any]:
        """Return what the index knows about a document."""
        return dict(self.db.execute("SELECT * FROM documents WHERE id = ?", (number,)).fetchone())

    def chunk(self, number: int) -> Chunk | None:
        """Return a chunk by its number; ``None`` when its note was changed or removed meanwhile."""
        row = self.db.execute("SELECT heading, context, text, about FROM chunks WHERE id = ?", (number,)).fetchone()
        return Chunk(row["heading"], row["context"], row["text"], row["about"]) if row else None

    def first_chunk(self, key: Key) -> Chunk | None:
        """Return the beginning of a document, if it is in the index and has text."""
        row = self.db.execute(
            "SELECT min(chunks.id) AS id FROM chunks JOIN documents ON documents.id = document "
            "WHERE source = ? AND address = ? AND name = ?", (key.source, key.address, key.id)).fetchone()
        return self.chunk(row["id"]) if row["id"] is not None else None

    def counts(self) -> dict[str, int]:
        """Count searchable documents, skipped ones and chunks."""
        row = self.db.execute("SELECT count(*) AS total, coalesce(sum(searchable), 0) AS searchable "
                              "FROM documents").fetchone()
        chunks = self.db.execute("SELECT count(*) FROM chunks").fetchone()[0]
        return {"documents": row["searchable"], "skipped": row["total"] - row["searchable"], "chunks": chunks}


@contextmanager
def open_catalogue(root: Path, rules: str, *, busy_seconds: float) -> Iterator[Catalogue]:
    """Open the index of a project, creating it when it is absent, damaged or made by other ``rules``."""
    folder = ensure_dir(root, FOLDER)
    layout = f"{_FORMAT};{rules}"
    try:
        db = _connect(folder, busy_seconds)
        try:
            ready = _is_ready(db, layout)
        except BaseException:
            db.close()
            raise
        if not ready:
            db.close()
            db = _create(root, folder, layout, busy_seconds)
        try:
            yield Catalogue(folder, db)
        finally:
            db.close()
    except sqlite3.OperationalError as exc:
        if "locked" in str(exc) or "busy" in str(exc):
            raise KernelError("store_busy", "Another process is updating the search index. Repeat the same "
                              "request.") from exc
        raise _failure(exc) from exc
    except sqlite3.Error as exc:
        raise _failure(exc) from exc


def discard(root: Path) -> None:
    """Delete the index files."""
    folder = ensure_dir(root, FOLDER)
    with lock(root, _LOCK):
        _discard(folder)


def _failure(exc: sqlite3.Error) -> KernelError:
    return KernelError("index_error", f"The search index cannot be used: {exc}.",
                       enable="flowkit index rebuild")


def _connect(folder: Path, busy_seconds: float) -> sqlite3.Connection:
    path = folder / _DATABASE
    for suffix in ("", "-wal", "-shm", "-journal"):
        try:
            info = (folder / (_DATABASE + suffix)).lstat()
        except FileNotFoundError:
            continue
        # SQLite can unlink a side file during lstat when the last connection closes.
        # As in the project store, zero links means it has gone, several mean it is shared.
        if not stat.S_ISREG(info.st_mode) or info.st_nlink > 1:
            raise KernelError("unsafe_store", "The search index must consist of private regular files.",
                              path=str(path) + suffix)
    db = sqlite3.connect(path, isolation_level=None, timeout=busy_seconds)
    db.row_factory = sqlite3.Row
    return db


def _is_ready(db: sqlite3.Connection, layout: str) -> bool:
    try:
        db.execute("PRAGMA synchronous = NORMAL")
        row = db.execute("SELECT layout FROM about").fetchone()
    except sqlite3.DatabaseError as exc:
        # Neither an empty nor a damaged file has the table. A lock says nothing about the content.
        if "locked" in str(exc) or "busy" in str(exc):
            raise
        return False
    return row is not None and row["layout"] == layout


def _create(root: Path, folder: Path, layout: str, busy_seconds: float) -> sqlite3.Connection:
    """Create the database under a lock, unless another process has just done it."""
    with lock(root, _LOCK):
        db = _connect(folder, busy_seconds)
        if _is_ready(db, layout):
            return db
        db.close()
        _discard(folder)
        db = _connect(folder, busy_seconds)
        try:
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("PRAGMA synchronous = NORMAL")
            db.execute("BEGIN IMMEDIATE")
            for statement in _TABLES:
                db.execute(statement)
            db.execute("CREATE TABLE about (layout TEXT NOT NULL)")
            db.execute("INSERT INTO about VALUES (?)", (layout,))
            db.execute("COMMIT")
        except BaseException:
            db.close()
            raise
        return db


def _discard(folder: Path) -> None:
    for item in folder.iterdir():
        if item.name != _LOCK.rpartition("/")[2] and not item.is_dir():
            item.unlink(missing_ok=True)
