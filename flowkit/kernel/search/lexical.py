"""Search by words: SQLite FTS5 over normalised text, ranked by BM25."""

from __future__ import annotations

from collections import Counter
from typing import Any, Collection, Mapping, Sequence

from .api import Hit, IndexedDocument, Retriever, SearchContext, Waiting
from .catalogue import Catalogue
from .normalize import Normalizer, shared_normalizer

_TABLE = ("CREATE VIRTUAL TABLE IF NOT EXISTS lexical "
          "USING fts5(context, body, tokenize = 'unicode61 remove_diacritics 0')")
# A word in the title or headings tells more than one in the text.
_RANK = "bm25(lexical, 2.0, 1.0)"
# Allow a few mentions in a small collection and use document share once it gives a higher threshold.
_FEW = 3
_RARE = 0.02
# Give a rare exact name greater weight than full query coverage at the same rank.
_NAMED = 1.1


class LexicalRetriever:
    """Finds documents that share word forms with the query. Always available."""

    name = "lexical"

    def __init__(self, catalogue: Catalogue, normalizer: Normalizer) -> None:
        self._catalogue = catalogue
        self._db = catalogue.db
        self._normalizer = normalizer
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

    def catch_up(self, documents: Collection[int] | None, seconds: float | None) -> None:
        """Nothing is ever delayed."""

    def waiting(self, documents: Collection[int] | None) -> Waiting:
        """Nothing is ever delayed."""
        return Waiting()

    def query(self, text: str, documents: Collection[int], limit: int) -> list[Hit]:
        """Return documents with any word of the query, ranked by their best chunk."""
        terms = self._normalizer.query_terms(text)
        if not terms:
            return []
        with self._catalogue.reading():
            return self._query(text, terms, documents, limit)

    def _query(self, text: str, terms: Sequence[str], documents: Collection[int], limit: int) -> list[Hit]:
        rows = self._db.execute(
            f"SELECT chunks.id AS chunk, document, {_RANK} AS rank FROM lexical "
            "JOIN chunks ON chunks.id = lexical.rowid WHERE lexical MATCH ? ORDER BY rank, chunk",
            (" OR ".join(map(_quoted, terms)),)).fetchall()
        coverage = self._coverage(text, terms, {row["chunk"]: row["document"] for row in rows})
        best: dict[int, Hit] = {}
        for row in rows:
            if row["document"] in documents and row["document"] not in best:
                best[row["document"]] = Hit(row["document"], row["chunk"], -row["rank"], coverage[row["document"]])
                if len(best) == limit:
                    break
        return list(best.values())

    def _coverage(self, text: str, terms: Sequence[str], owners: Mapping[int, int]) -> dict[int, float]:
        """Return the largest share of the words of the query that one chunk of each document has.

        ``owners`` maps the found chunks to their documents. A rare name covers more than the whole query:
        whoever writes one wants the documents that have it, whatever else the query says.
        """
        chunks = {term: {row["rowid"] for row in self._db.execute(
            "SELECT rowid FROM lexical WHERE lexical MATCH ?", (_quoted(term),))} for term in terms}
        matched = Counter(chunk for found in chunks.values() for chunk in found)
        result: dict[int, float] = {}
        for chunk, document in owners.items():
            result[document] = max(result.get(document, 0.0), matched[chunk] / len(terms))
        total = self._db.execute("SELECT count(*) FROM documents").fetchone()[0]
        for name in self._normalizer.query_names(text):
            having = {owners[chunk] for chunk in set.intersection(*(chunks.get(stem, set()) for stem in name))}
            if len(having) <= max(_FEW, total * _RARE):
                result.update(dict.fromkeys(having, _NAMED))
        return result

    def status(self) -> dict[str, Any]:
        """There is nothing to report beyond the counts of the catalogue."""
        return {}


def _quoted(term: str) -> str:
    return f'"{term}"'


def lexical_retriever(catalogue: Catalogue, context: SearchContext) -> Retriever:
    """Build the retriever for the registry."""
    return LexicalRetriever(catalogue, shared_normalizer(context))
