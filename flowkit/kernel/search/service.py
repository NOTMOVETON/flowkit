"""Search in one project: the default of ``SearchService``, built on the index and its parts."""

from __future__ import annotations

from functools import cached_property
from pathlib import Path
from typing import Any, Callable, Sequence

from ..errors import KernelError
from ..storage.api import Change, StorageService
from .api import Key, Request, SearchContext
from .catalogue import discard
from .index import SearchIndex, open_index
from .notes import NOTES, note_document
from .pipeline import search, unfinished
from .scope import scope_of

# A registration does not wait long for a busy index: the next search finds what was missed.
_OBSERVER_SECONDS = 1.0


class Search:
    """The search of a project. Its index lies next to the project and follows registered changes."""

    def __init__(self, root: Path, context: Callable[[], SearchContext]) -> None:
        self._root = root
        self._read_context = context

    @cached_property
    def _context(self) -> SearchContext:
        return self._read_context()

    def search(self, storage: StorageService, request: Request) -> dict[str, Any]:
        """Return the found notes, the closest and best first, and what limited the search."""
        scope = scope_of(storage.project, request)
        with open_index(self._root, self._context) as index:
            return search(index, storage, request, scope)

    def follow(self, changes: Sequence[Change]) -> None:
        """Take in registered changes. A failure is not reported: the next search finds what was missed."""
        registered = [change for change in changes if change.event != "found"]  # Nobody has registered a found edit yet.
        if not registered:
            return
        try:
            with open_index(self._root, self._context, busy_seconds=_OBSERVER_SECONDS) as index, index.changing():
                for change in registered:
                    self._take_in(index, change)
        except (KernelError, OSError):
            pass

    def _take_in(self, index: SearchIndex, change: Change) -> None:
        address = change.instance.address
        if change.previous is not None and change.previous.id != change.entry.id:
            index.remove(Key(NOTES, address, change.previous.id))
        document = None
        if change.event != "forgotten":
            document = note_document(self._root, change.instance, change.path, change.entry)
        if document is None:
            index.remove(Key(NOTES, address, change.entry.id))
        else:
            index.put(document)

    def status(self, storage: StorageService) -> dict[str, Any]:
        """Describe the index and how much of it is outdated."""
        with open_index(self._root, self._context) as index:
            found = index.outdated(storage, list(self._context.parts.sources.values()))
            return {"outdated": len(found.changed) + len(found.removed), **_described(index),
                    **unfinished(index.waiting(None))}

    def update(self, storage: StorageService, *, rebuild: bool = False, seconds: float | None = None) -> dict[str, Any]:
        """Index everything now, with ``rebuild`` from nothing, and describe the result.

        The texts are read in any case; computing vectors stops soon after ``seconds``, and the next call goes on.
        """
        context = self._context
        if rebuild:
            discard(self._root)
        with open_index(self._root, context) as index:
            updated = index.refresh(storage, list(context.parts.sources.values()))
            for name in list(index.retrievers):
                index.catch_up(name, None, seconds)
            return {**updated, **_described(index), **unfinished(index.waiting(None))}


def _described(index: SearchIndex) -> dict[str, Any]:
    working = {name: {"available": True, **retriever.status()} for name, retriever in index.retrievers.items()}
    broken = {item.pop("method"): {"available": False, **item} for item in index.problems()}
    return {**index.catalogue.counts(), "methods": {**working, **broken}}
