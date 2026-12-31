"""Join the results of several retrievers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

from .api import Hit

# Small, so that being first means clearly more than being fifth.
_K = 5
# How fast a hit loses weight when it covers less of the query: half of the words count for an eighth.
_STEEPNESS = 3


@dataclass(frozen=True)
class Fused:
    """A document found directly. ``chunk`` comes from the retriever that adds most to its ``score``: ``best``."""

    document: int
    chunk: int
    found_by: tuple[str, ...]
    score: float
    best: float


def fuse(rankings: Mapping[str, Sequence[Hit]]) -> list[Fused]:
    """Rank documents by reciprocal rank fusion, which needs no comparable scores.

    A hit counts by the share of the query it covers. Otherwise a single common word would weigh as much
    as the best match by meaning. Equal scores keep the order of the retrievers.
    """
    found: dict[int, Fused] = {}
    for name, hits in rankings.items():
        for rank, hit in enumerate(hits, 1):
            score, known = hit.coverage ** _STEEPNESS / (_K + rank), found.get(hit.document)
            if known is None:
                found[hit.document] = Fused(hit.document, hit.chunk, (name,), score, score)
            else:
                chunk = hit.chunk if score > known.best else known.chunk
                found[hit.document] = Fused(hit.document, chunk, (*known.found_by, name), known.score + score,
                                            max(score, known.best))
    return sorted(found.values(), key=lambda item: -item.score)
