"""Join the results of several retrievers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

from .api import Hit

_K = 60


@dataclass(frozen=True)
class Fused:
    """A document found directly. ``chunk`` comes from the retriever that ranks the document best."""

    document: int
    chunk: int
    found_by: tuple[str, ...]
    score: float
    rank: int


def fuse(rankings: Mapping[str, Sequence[Hit]]) -> list[Fused]:
    """Rank documents by reciprocal rank fusion, which needs no comparable scores."""
    found: dict[int, Fused] = {}
    for name, hits in rankings.items():
        for rank, hit in enumerate(hits, 1):
            score, known = 1 / (_K + rank), found.get(hit.document)
            if known is None:
                found[hit.document] = Fused(hit.document, hit.chunk, (name,), score, rank)
            else:
                chunk = hit.chunk if rank < known.rank else known.chunk
                found[hit.document] = Fused(hit.document, chunk, (*known.found_by, name), known.score + score,
                                            min(rank, known.rank))
    return sorted(found.values(), key=lambda item: -item.score)
