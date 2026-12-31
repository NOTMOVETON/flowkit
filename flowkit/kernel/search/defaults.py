"""The parts of search that FlowKit comes with."""

from __future__ import annotations

from .api import SearchParts
from .careful import local_reranker
from .chunk import HeadingChunker
from .embedders import http_embedder, local_embedder
from .lexical import lexical_retriever
from .models import PRESETS, RERANKER
from .notes import NotesSource
from .semantic import semantic_retriever


def default_parts() -> SearchParts:
    """Build a registry that the caller may change."""
    return SearchParts(
        sources={NotesSource.name: NotesSource()},
        retrievers={"lexical": lexical_retriever, "semantic": semantic_retriever},
        embedders={"local": local_embedder, "http": http_embedder},
        models=dict(PRESETS),
        chunker=HeadingChunker(),
        reranker=local_reranker,
        reranker_model=RERANKER)
