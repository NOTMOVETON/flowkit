"""Search by meaning: the cosine between the vector of the query and those of all chunks."""

from __future__ import annotations

from time import monotonic
from typing import Any, Collection

from ..errors import KernelError
from .api import Embedder, Hit, IndexedDocument, Retriever, SearchContext, Waiting
from .catalogue import Catalogue
from .chunk import clip
from .optional import require_packages
from .vectors import VectorStore

# The first batch is small because a local model takes a while for each text. A service is quicker, and its batches grow.
_FIRST_BATCH = 4
_LARGEST_BATCH = 64
_QUICK_SECONDS = 0.5
# Keep positive matches in small result sets. In larger sets the average gives a baseline:
# require a score at least halfway from the average to the best to cut weak matches.
_JUDGED = 10
_SHARE = 0.5


class SemanticRetriever:
    """Finds documents close in meaning. Vectors are computed on demand, a batch at a time."""

    name = "semantic"

    def __init__(self, catalogue: Catalogue, embedder: Embedder, context: SearchContext) -> None:
        self._catalogue = catalogue
        self._embedder = embedder
        self._vectors = VectorStore(catalogue, embedder.id, context.kept)
        self._progress = context.progress
        self._embedded = 0

    def update(self, document: IndexedDocument) -> None:
        """A changed chunk has a digest without a vector, which is all :meth:`catch_up` needs."""

    def remove(self, document_id: int) -> None:
        """Vectors stay for a while: the same text may come back, for example with another git branch."""

    def catch_up(self, documents: Collection[int] | None, seconds: float | None) -> None:
        """Compute missing vectors. Each batch is stored at once, so an interrupted run loses little."""
        started = begun = monotonic()
        missing = self._vectors.missing(documents)
        digests, done, size = list(missing), 0, _FIRST_BATCH
        while done < len(digests):
            batch = digests[done:done + size]
            # A note may be registered again while this runs; its new chunks wait for the next run.
            chunks = {digest: chunk for digest in batch if (chunk := self._catalogue.chunk(missing[digest]))}
            texts = [clip(chunk.content, self._embedder.max_tokens) for chunk in chunks.values()]
            vectors = self._embedder.embed_documents(texts) if texts else []
            took, begun = monotonic() - begun, monotonic()
            if texts:
                # The first batch also loads the model, so it says nothing about the pace.
                self._vectors.add(list(chunks), vectors, took if done else None)
            done += len(batch)
            self._embedded += len(texts)
            size = min(size * 2, _LARGEST_BATCH) if took < _QUICK_SECONDS else size
            if documents is None:
                self._progress(done, len(digests), self._seconds(len(digests) - done))
            if seconds is not None and begun - started >= seconds:
                break
        if documents is None and done == len(digests):
            self._vectors.prune()

    def waiting(self, documents: Collection[int] | None) -> Waiting:
        """Count the chunks without a vector."""
        chunks = len(self._vectors.missing(documents))
        return Waiting(chunks, self._seconds(chunks))

    def _seconds(self, chunks: int) -> float | None:
        """Estimate how long chunks take: by what this machine needed so far, else by what the embedder says."""
        pace = self._vectors.pace() or self._embedder.pace
        return None if pace is None else chunks * pace

    def query(self, text: str, documents: Collection[int], limit: int) -> list[Hit]:
        """Return the closest documents."""
        if not documents or not self._vectors.count():
            return []
        found = self._vectors.nearest(self._embedder.embed_query(clip(text, self._embedder.max_tokens)), documents)
        return [Hit(*item) for item in _related(found)[:limit]]

    def status(self) -> dict[str, Any]:
        """Return the embedder, how far the vectors are and how many were computed by this command."""
        return {"embedder": self._embedder.id, "embedded_chunks": self._vectors.count(),
                **({"embedded_now": self._embedded} if self._embedded else {})}


def _related(found: list[tuple[int, int, float]]) -> list[tuple[int, int, float]]:
    """Leave out documents whose similarity says nothing; ``found`` is sorted, the best first."""
    floor = 0.0
    if len(found) > _JUDGED:
        best = found[0][2]
        average = sum(score for _, _, score in found) / len(found)
        floor = average + _SHARE * (best - average)
    return [item for item in found if item[2] > 0 and item[2] >= floor]


def semantic_retriever(catalogue: Catalogue, context: SearchContext) -> Retriever:
    """Build the retriever with the configured embedder, or explain why it is not available."""
    kind = context.config.semantic
    if kind == "off":
        if "semantic" in context.config.decided_by_project:
            raise KernelError("semantic_off", "The project switched semantic search off, with search.semantic: off in "
                              "its flowkit.yaml.")
        raise KernelError("semantic_off", "Semantic search is switched off in the settings.",
                          enable="flowkit config search.semantic local")
    # The embedder comes first: a local one names everything that is missing, not only this package.
    embedder = context.parts.embedders[kind](context)
    require_packages("numpy")
    return SemanticRetriever(catalogue, embedder, context)
