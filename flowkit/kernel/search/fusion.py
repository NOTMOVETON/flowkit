"""Join the results of several retrievers for several formulations of one question."""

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
    """A document found directly.

    ``chunk`` comes from the hit that adds most to ``score``, which is ``best``, and ``formulation`` is the number of
    the formulation it answers. ``formulations`` numbers all that found the document.
    """

    document: int
    chunk: int
    found_by: tuple[str, ...]
    formulations: tuple[int, ...]
    formulation: int
    score: float
    best: float


def fuse(rankings: Sequence[Mapping[str, Sequence[Hit]]]) -> list[Fused]:
    """Rank documents by reciprocal rank fusion, which needs no comparable scores.

    ``rankings`` has the hits of every retriever for each formulation, and all of them count the same, so a document
    that several formulations find rises. A hit counts by the share of the query it covers. Otherwise a single common
    word would weigh as much as the best match by meaning. Equal scores keep the order of the retrievers.
    """
    found: dict[int, Fused] = {}
    for number, methods in enumerate(rankings):
        for name, hits in methods.items():
            for rank, hit in enumerate(hits, 1):
                score, known = hit.coverage ** _STEEPNESS / (_K + rank), found.get(hit.document)
                if known is None:
                    found[hit.document] = Fused(hit.document, hit.chunk, (name,), (number,), number, score, score)
                    continue
                chunk, formulation, best = max(
                    (known.chunk, known.formulation, known.best), (hit.chunk, number, score), key=lambda item: item[2])
                found[hit.document] = Fused(
                    hit.document, chunk, tuple(dict.fromkeys((*known.found_by, name))),
                    tuple(dict.fromkeys((*known.formulations, number))), formulation, known.score + score, best)
    return sorted(found.values(), key=lambda item: -item.score)
