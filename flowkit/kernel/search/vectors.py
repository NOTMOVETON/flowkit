"""Vectors of chunks: a float32 matrix in a file next to the database that knows its rows.

Rows are only appended, and a new matrix gets a new file name, so a reader never sees a row change.
The database is committed after the file, so every row it names is complete. NumPy is imported on
use: the package is optional.
"""

from __future__ import annotations

import os
import secrets
import sqlite3
from typing import TYPE_CHECKING, Any, Collection, Sequence

from ..errors import KernelError
from .catalogue import Catalogue

if TYPE_CHECKING:
    import numpy as np

_TABLES = (
    "CREATE TABLE IF NOT EXISTS matrix (embedder TEXT NOT NULL, dim INTEGER NOT NULL, file TEXT NOT NULL, "
    "rows INTEGER NOT NULL)",
    "CREATE TABLE IF NOT EXISTS vectors (digest TEXT PRIMARY KEY, row INTEGER NOT NULL) WITHOUT ROWID",
)
_PREFIX = "vectors-"
_FLOAT_BYTES = 4
# The file is rewritten when it holds this many times more rows than are in use.
_WASTE = 2


class VectorStore:
    """The vectors made by one embedder. Those of another embedder are replaced as a whole."""

    def __init__(self, catalogue: Catalogue, embedder: str) -> None:
        self._catalogue = catalogue
        self._db = catalogue.db
        self._embedder = embedder
        for statement in _TABLES:
            self._db.execute(statement)

    def missing(self, documents: Collection[int] | None) -> dict[str, int]:
        """Return the digests of chunks without a vector, each with one chunk that has it."""
        known = "SELECT digest FROM vectors" if self._matrix() is not None else "SELECT NULL WHERE 0"
        rows = self._db.execute(f"SELECT id, document, digest FROM chunks WHERE digest NOT IN ({known}) ORDER BY id")
        found: dict[str, int] = {}
        for row in rows:
            if documents is None or row["document"] in documents:
                found.setdefault(row["digest"], row["id"])
        return found

    def add(self, digests: Sequence[str], vectors: Sequence[Sequence[float]]) -> None:
        """Store vectors normalised to length one."""
        import numpy as np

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
        if replaced:
            self._clean()

    def nearest(self, vector: Sequence[float], documents: Collection[int]) -> list[tuple[int, int, float]]:
        """Return the best chunk of every document as (document, chunk, cosine), the closest first."""
        import numpy as np

        loaded = self._load(documents) or self._load(documents)
        if loaded is None:
            return []
        matrix, rows, values = loaded
        query = _unit(np.asarray([vector], dtype=np.float32))[0]
        if len(query) != matrix["dim"]:
            raise KernelError("embedding_failed", "The embedder changed the size of its vectors.",
                              enable="flowkit index rebuild")
        scores = values @ query
        best: dict[int, tuple[int, int, float]] = {}
        for row in rows:
            score = float(scores[row["row"]])
            if row["document"] not in best or score > best[row["document"]][2]:
                best[row["document"]] = (row["document"], row["chunk"], score)
        return sorted(best.values(), key=lambda item: (-item[2], item[1]))

    def _load(self, documents: Collection[int]) -> tuple[dict[str, Any], list[sqlite3.Row], np.ndarray] | None:
        """Read the matrix with its rows in use. ``None``: there is none, or it was replaced meanwhile."""
        with self._catalogue.reading():
            matrix = self._matrix()
            if matrix is None:
                return None
            rows = self._db.execute(
                "SELECT document, chunks.id AS chunk, row FROM chunks JOIN vectors USING (digest) ORDER BY chunks.id")
            used = [row for row in rows if row["document"] in documents]
            try:
                return matrix, used, self._read(matrix)
            except FileNotFoundError:
                return None

    def count(self) -> int:
        """Count the chunks that have a vector."""
        if self._matrix() is None:
            return 0
        return self._db.execute("SELECT count(*) FROM chunks JOIN vectors USING (digest)").fetchone()[0]

    def prune(self) -> None:
        """Delete vectors of chunks that no longer exist and rewrite the file when most of it is unused."""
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
        import numpy as np

        count = matrix["rows"] * matrix["dim"]
        values = np.fromfile(self._catalogue.folder / matrix["file"], dtype="<f4", count=count)
        return values.reshape(matrix["rows"], matrix["dim"])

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
