"""Search by words: SQLite FTS5 over normalised text, ranked by BM25."""

from __future__ import annotations

from typing import Any, Collection

from .api import Hit, IndexedDocument, Retriever, SearchContext
from .catalogue import Catalogue
from .normalize import Normalizer

_TABLE = ("CREATE VIRTUAL TABLE IF NOT EXISTS lexical "
          "USING fts5(context, body, tokenize = 'unicode61 remove_diacritics 0')")
# A word in the title or headings tells more than one in the text.
_RANK = "bm25(lexical, 2.0, 1.0)"


class LexicalRetriever:
    """Finds documents that share word forms with the query. Always available."""

    name = "lexical"

    def __init__(self, catalogue: Catalogue) -> None:
        self._db = catalogue.db
        self._normalizer = Normalizer()
        self._db.execute(_TABLE)

    def update(self, document: IndexedDocument) -> None:
        """Index the words of every chunk."""
        self._db.executemany("INSERT INTO lexical (rowid, context, body) VALUES (?, ?, ?)", [
            (number, self._normalizer.normalize(chunk.context), self._normalizer.normalize(chunk.text))
            for number, chunk in document.chunks.items()])

    def remove(self, document_id: int) -> None:
        """Forget the words of a document."""
        self._db.execute("DELETE FROM lexical WHERE rowid IN (SELECT id FROM chunks WHERE document = ?)",
                         (document_id,))

    def catch_up(self, documents: Collection[int] | None, seconds: float | None) -> int:
        """Nothing is ever delayed."""
        return 0

    def query(self, text: str, documents: Collection[int], limit: int) -> list[Hit]:
        """Return documents with any word of the query, ranked by their best chunk."""
        terms = self._normalizer.query_terms(text)
        if not terms:
            return []
        rows = self._db.execute(
            f"SELECT chunks.id AS chunk, document, {_RANK} AS rank FROM lexical "
            "JOIN chunks ON chunks.id = lexical.rowid WHERE lexical MATCH ? ORDER BY rank, chunk", (" OR ".join(f'"{term}"' for term in terms),))
        best: dict[int, Hit] = {}
        for row in rows:
            if row["document"] in documents and row["document"] not in best:
                best[row["document"]] = Hit(row["document"], row["chunk"], -row["rank"])
                if len(best) == limit:
                    break
        return list(best.values())

    def status(self) -> dict[str, Any]:
        """There is nothing to report beyond the counts of the catalogue."""
        return {}


def lexical_retriever(catalogue: Catalogue, context: SearchContext) -> Retriever:
    """Build the retriever for the registry."""
    return LexicalRetriever(catalogue)
