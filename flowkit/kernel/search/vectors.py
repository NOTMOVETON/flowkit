"""Vectors of chunks: a float32 matrix in a file next to the database that knows its rows.

Rows are only appended, and a new matrix gets a new file name, so a reader never sees a row change.
The database is committed after the file, so every row it names is complete. NumPy is imported on
use: the package is optional.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
import secrets
import sqlite3
from typing import TYPE_CHECKING, Any, Collection, Sequence

from ..errors import KernelError
from ..io.kept import Kept
from .catalogue import Catalogue

if TYPE_CHECKING:
    import numpy as np

_TABLES = (
    "CREATE TABLE IF NOT EXISTS matrix (embedder TEXT NOT NULL, dim INTEGER NOT NULL, file TEXT NOT NULL, "
    "rows INTEGER NOT NULL)",
    "CREATE TABLE IF NOT EXISTS vectors (digest TEXT PRIMARY KEY, row INTEGER NOT NULL) WITHOUT ROWID",
    "CREATE TABLE IF NOT EXISTS pace (embedder TEXT PRIMARY KEY, chunks INTEGER NOT NULL, seconds REAL NOT NULL)",
)
_PREFIX = "vectors-"
_FLOAT_BYTES = 4
# The file is rewritten when it holds this many times more rows than are in use.
_WASTE = 2
# So many chunks must have been timed before their pace is believed.
_TIMED = 16


@dataclass(frozen=True)
class _Loaded:
    """The vectors in use: for each the document and the chunk it belongs to and its row in ``values``."""

    documents: np.ndarray
    chunks: np.ndarray
    rows: np.ndarray
    values: np.ndarray


class VectorStore:
    """The vectors made by one embedder. Those of another embedder are replaced as a whole.

    A long-lived process keeps the loaded vectors in ``kept`` until something changes in the index.
    """

    def __init__(self, catalogue: Catalogue, embedder: str, kept: Kept) -> None:
        self._catalogue = catalogue
        self._db = catalogue.db
        self._embedder = embedder
        self._loaded: _Loaded | None = None
        self._latest: dict[str, tuple[Any, Any]] = kept.get(("vectors", str(catalogue.folder)), dict)
        self._complete: dict[str, Any] = kept.get(("complete", str(catalogue.folder)), dict)
        for statement in _TABLES:
            self._db.execute(statement)

    def missing(self, documents: Collection[int] | None) -> dict[str, int]:
        """Return the digests of chunks without a vector, each with one chunk that has it."""
        with self._catalogue.reading():
            matrix = self._matrix()
            stamp = self._stamp(matrix) if matrix is not None else None
            if stamp is not None and self._complete.get(self._embedder) == stamp:
                return {}
            lacking = "WHERE digest NOT IN (SELECT digest FROM vectors)" if matrix is not None else ""
            rows = self._db.execute(f"SELECT id, document, digest FROM chunks {lacking} ORDER BY id").fetchall()
        if not rows and stamp is not None:
            self._complete[self._embedder] = stamp
        found: dict[str, int] = {}
        for row in rows:
            if documents is None or row["document"] in documents:
                found.setdefault(row["digest"], row["id"])
        return found

    def pace(self) -> float | None:
        """Return how many seconds a chunk took on this machine, once enough of them were timed."""
        row = self._db.execute("SELECT chunks, seconds FROM pace WHERE embedder = ?", (self._embedder,)).fetchone()
        return row["seconds"] / row["chunks"] if row and row["chunks"] >= _TIMED else None

    def add(self, digests: Sequence[str], vectors: Sequence[Sequence[float]], seconds: float | None = None) -> None:
        """Store vectors normalised to length one. ``seconds`` is how long it took to compute them, if that counts."""
        import numpy as np

        self._loaded = None
        values = _unit(np.asarray(vectors, dtype=np.float32))
        if values.ndim != 2 or len(values) != len(digests) or not np.isfinite(values).all():
            raise KernelError("embedding_failed", "The embedder did not return one vector for each text.")
        with self._catalogue.writing():
            matrix = self._matrix()
            replaced = matrix is None or matrix["dim"] != values.shape[1]
            if matrix is None or replaced:
                matrix = self._start(values.shape[1])
            fresh = [index for index, digest in enumerate(digests) if not self._db.execute(
                "SELECT 1 FROM vectors WHERE digest = ?", (digest,)).fetchone()]
            self._append(matrix, values[fresh])
            self._db.executemany("INSERT INTO vectors VALUES (?, ?)", [
                (digests[index], matrix["rows"] + offset) for offset, index in enumerate(fresh)])
            self._db.execute("UPDATE matrix SET rows = rows + ?", (len(fresh),))
            if seconds is not None:
                self._db.execute("INSERT INTO pace VALUES (?, ?, ?) ON CONFLICT DO UPDATE SET "
                                 "chunks = chunks + excluded.chunks, seconds = seconds + excluded.seconds",
                                 (self._embedder, len(digests), seconds))
        if replaced:
            self._clean()

    def nearest(self, vector: Sequence[float], documents: Collection[int]) -> list[tuple[int, int, float]]:
        """Return the best chunk of every document as (document, chunk, cosine), the closest first."""
        import numpy as np

        loaded = self._loaded = self._loaded or self._load() or self._load()
        if loaded is None:
            return []
        query = _unit(np.asarray([vector], dtype=np.float32))[0]
        if len(query) != loaded.values.shape[1]:
            raise KernelError("embedding_failed", "The embedder changed the size of its vectors.",
                              enable="flowkit index rebuild")
        # Not ``@``: it would wake a thread on every core for a few milliseconds of work.
        scores = np.einsum("ij,j->i", loaded.values, query)[loaded.rows]
        order = np.argsort(-scores, kind="stable")
        owners, first = np.unique(loaded.documents[order], return_index=True)
        best = [int(order[place]) for owner, place in sorted(zip(owners.tolist(), first.tolist()),
                                                             key=lambda item: item[1]) if owner in documents]
        return [(int(loaded.documents[index]), int(loaded.chunks[index]), float(scores[index])) for index in best]

    def _load(self) -> _Loaded | None:
        """Read the vectors in use. ``None``: there are none, or they were replaced meanwhile."""
        import numpy as np

        with self._catalogue.reading():
            matrix = self._matrix()
            if matrix is None:
                return None
            stamp = self._stamp(matrix)
            known, loaded = self._latest.get(self._embedder, (None, None))
            if known == stamp:
                return loaded
            found = self._db.execute("SELECT document, chunks.id, row FROM chunks JOIN vectors USING (digest) "
                                     "ORDER BY chunks.id").fetchall()
            table = np.array([tuple(row) for row in found], dtype=np.int64).reshape(-1, 3)
            try:
                loaded = _Loaded(table[:, 0], table[:, 1], table[:, 2], self._read(matrix))
            except FileNotFoundError:
                return None
            self._latest[self._embedder] = stamp, loaded
            return loaded

    def _stamp(self, matrix: Any) -> tuple[Any, ...]:
        """Name the state of the index. Rows of both tables and of the file never change; they only come and go."""
        return matrix["file"], matrix["rows"], *self._db.execute("SELECT count(*), max(id) FROM chunks").fetchone()

    def count(self) -> int:
        """Count the chunks that have a vector."""
        if self._matrix() is None:
            return 0
        return self._db.execute("SELECT count(*) FROM chunks JOIN vectors USING (digest)").fetchone()[0]

    def prune(self) -> None:
        """Delete vectors of chunks that no longer exist and rewrite the file when most of it is unused."""
        self._loaded = None
        with self._catalogue.writing():
            matrix = self._matrix()
            if matrix is None:
                return
            self._db.execute("DELETE FROM vectors WHERE digest NOT IN (SELECT digest FROM chunks)")
            left = self._db.execute("SELECT digest, row FROM vectors ORDER BY row").fetchall()
            if matrix["rows"] > _WASTE * len(left):
                values = self._read(matrix)[[row["row"] for row in left]]
                self._append(self._start(matrix["dim"]), values)
                self._db.executemany("INSERT INTO vectors VALUES (?, ?)",
                                     [(row["digest"], number) for number, row in enumerate(left)])
                self._db.execute("UPDATE matrix SET rows = ?", (len(left),))
        self._clean()

    def _matrix(self) -> dict[str, Any] | None:
        """Return the current matrix if it is intact and belongs to this embedder."""
        row = self._db.execute("SELECT * FROM matrix").fetchone()
        if row is None or row["embedder"] != self._embedder:
            return None
        try:
            size = (self._catalogue.folder / row["file"]).stat().st_size
        except FileNotFoundError:
            return None
        return dict(row) if size >= row["rows"] * row["dim"] * _FLOAT_BYTES else None

    def _start(self, dim: int) -> dict[str, Any]:
        """Replace everything with an empty matrix."""
        matrix = {"embedder": self._embedder, "dim": dim, "file": f"{_PREFIX}{secrets.token_hex(8)}.f32", "rows": 0}
        self._db.execute("DELETE FROM vectors")
        self._db.execute("DELETE FROM matrix")
        self._db.execute("INSERT INTO matrix VALUES (:embedder, :dim, :file, :rows)", matrix)
        return matrix

    def _append(self, matrix: dict[str, Any], values: np.ndarray) -> None:
        """Write rows after the known ones, over whatever an interrupted process left there."""
        path = self._catalogue.folder / matrix["file"]
        with open(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600), "wb") as stream:
            stream.seek(matrix["rows"] * matrix["dim"] * _FLOAT_BYTES)
            stream.write(values.astype("<f4").tobytes())
            stream.flush()
            os.fsync(stream.fileno())

    def _read(self, matrix: dict[str, Any]) -> np.ndarray:
        """Map the rows into memory. They stay readable when the file is replaced meanwhile."""
        import numpy as np

        shape = matrix["rows"], matrix["dim"]
        return np.memmap(self._catalogue.folder / matrix["file"], dtype="<f4", mode="r", shape=shape) if (
            matrix["rows"]) else np.empty(shape, dtype="<f4")

    def _clean(self) -> None:
        """Delete files of earlier matrices. No other process can be creating one meanwhile."""
        with self._catalogue.writing():
            current = self._db.execute("SELECT file FROM matrix").fetchone()["file"]
            for item in self._catalogue.folder.glob(f"{_PREFIX}*"):
                if item.name != current:
                    item.unlink(missing_ok=True)


def _unit(values: np.ndarray) -> np.ndarray:
    import numpy as np

    if values.ndim != 2:
        return values
    lengths = np.linalg.norm(values, axis=1, keepdims=True)
    return values / np.where(lengths == 0, 1, lengths)
