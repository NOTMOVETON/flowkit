"""Careful search: a reranker reads the best hits together with the question."""

from __future__ import annotations

from time import monotonic
from typing import Any, Sequence

from ..errors import KernelError
from .api import Reranker, SearchContext
from .chunk import clip
from .fusion import Fused
from .index import SearchIndex
from .inference import LocalModelRunner, local_runner

FETCH_COMMAND = "flowkit fetch-model --reranker"
_CANDIDATES = 20
_NAME = "careful"
# Both orders count equally. Two fifth places beat a first and a twentieth.
_K = 10


class LocalReranker:
    """Runs a downloaded cross-encoder on this machine."""

    def __init__(self, identifier: str, runner: LocalModelRunner) -> None:
        self.id = identifier
        self._runner = runner

    def scores(self, query: str, texts: Sequence[str]) -> Sequence[float]:
        """Return the raw score of every text."""
        return [self._runner.use(lambda model: float(model.run(query, text)[0])) for text in texts]


def local_reranker(context: SearchContext) -> Reranker:
    """Build the reranker that FlowKit comes with."""
    model = context.parts.reranker_model
    return LocalReranker(model.name, local_runner(context, model, FETCH_COMMAND, "reranking_failed"))


def reorder(index: SearchIndex, query: str, items: list[Fused]) -> tuple[list[Fused], dict[str, Any]]:
    """Let the reranker judge the first hits. Return the new order and what that cost.

    Without the reranker the order stays, and the index tells why.
    """
    started = monotonic()
    chunks = [(item, index.catalogue.chunk(item.chunk)) for item in items[:_CANDIDATES]]
    candidates = [item for item, chunk in chunks if chunk]
    texts = [clip(chunk.content, index.context.parts.reranker_model.max_tokens) for _, chunk in chunks if chunk]
    try:
        reranker = index.context.parts.reranker(index.context)
        # Judge against the question as asked. The retrieval order already reflects the rewordings.
        scores = reranker.scores(query, texts) if texts else []
        if len(scores) != len(texts):
            raise KernelError("reranking_failed", "The reranker did not return one score for each text.")
    except KernelError as exc:
        index.unavailable[_NAME] = exc
        return items, {}
    judged = sorted(range(len(candidates)), key=lambda place: -scores[place])
    worth = {place: 1 / (_K + 1 + place) + 1 / (_K + 1 + rank) for rank, place in enumerate(judged)}
    order = sorted(worth, key=lambda place: (-worth[place], place))
    return [*(candidates[place] for place in order), *items[_CANDIDATES:]], {
        _NAME: {"reranker": reranker.id, "read": len(texts), "seconds": round(monotonic() - started, 1)}}
