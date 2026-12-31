"""Commands of the search area."""

from __future__ import annotations

from functools import cached_property
import os
from typing import TYPE_CHECKING, Any

from ..config import merge_search
from ..errors import KernelError
from ..io.paths import relative_path
from ..project.config import load_config
from ..search.api import Key, SearchContext, SearchParts
from ..search.catalogue import discard
from ..search.defaults import default_parts
from ..search.index import SearchIndex, open_index
from ..search.models import choose_model, fetch
from ..search.notes import NOTES, note_document
from ..search.pipeline import Request, search
from ..search.scope import scope_of
from ..storage.service import Change
from .base import Command, arguments, flag, text
from .storage import open_storage

if TYPE_CHECKING:
    from ..api import Kernel

_MAX_DEPTH = 8
_MAX_LIMIT = 100
_DEFAULT_LIMIT = 20
# A registration does not wait long for a busy index: the next search finds what was missed.
_OBSERVER_SECONDS = 1.0


def search_parts(kernel: Kernel) -> SearchParts:
    """Return the search registry of a kernel. Other areas add their document sources to it in ``setup``."""
    parts = getattr(kernel, "search_parts", None)
    if parts is None:
        parts = default_parts()
        setattr(kernel, "search_parts", parts)
    return parts


def _context(kernel: Kernel) -> SearchContext:
    user = kernel.config.load().get("search", {})
    return SearchContext(merge_search(user, load_config(kernel.root).search), search_parts(kernel), kernel.user.models,
                         os.environ)


class _Follower:
    """Keeps the index up to date with registered changes.

    A failure is not reported, because the index catches up from the maps at the next search.
    """

    def __init__(self, kernel: Kernel) -> None:
        self._kernel = kernel

    @cached_property
    def _context(self) -> SearchContext:
        return _context(self._kernel)

    def __call__(self, change: Change) -> None:
        """Observe one change."""
        if change.event == "found":
            return  # Nobody has registered this edit yet.
        try:
            with open_index(self._kernel.root, self._context, busy_seconds=_OBSERVER_SECONDS) as index:
                self._follow(index, change)
        except (KernelError, OSError):
            pass

    def _follow(self, index: SearchIndex, change: Change) -> None:
        address = change.instance.address
        if change.previous is not None and change.previous.id != change.entry.id:
            index.remove(Key(NOTES, address, change.previous.id))
        document = None
        if change.event != "forgotten":
            document = note_document(self._kernel.root, change.instance, change.path, change.entry)
        if document is None:
            index.remove(Key(NOTES, address, change.entry.id))
        else:
            index.put(document)


def setup(kernel: Kernel) -> None:
    """Join the kernel: the index follows every registered change."""
    search_parts(kernel)
    kernel.change_observers.append(_Follower(kernel))


def _search(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    storage = open_storage(kernel)
    acting = storage.project.instance(args["instance"])
    scope = scope_of(storage.project, acting, within=args.get("in"), tree=args.get("tree"),
                     whole=args.get("project", False))
    request = Request(
        args["query"], acting, tuple(scope), depth=args.get("depth", 0), limit=args.get("limit", _DEFAULT_LIMIT),
        types=frozenset(name.rpartition(".")[2] for name in args.get("type", ())),
        folders=frozenset(relative_path(folder, "folder") for folder in args.get("folder", ())),
        archive=args.get("archive", False))
    with open_index(kernel.root, _context(kernel)) as index:
        return search(index, storage, request)


def _index(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    context = _context(kernel)
    action = args.get("action", "status")
    if action == "fetch-model":
        model = choose_model(context.parts.models, context.config.model)
        fetched = fetch(model, kernel.user.models)
        return {"model": model.name, "fetched": fetched, "folder": str(model.folder(kernel.user.models))}
    storage = open_storage(kernel)
    if action == "rebuild":
        discard(kernel.root)
    sources = list(context.parts.sources.values())
    result: dict[str, Any] = {}
    with open_index(kernel.root, context) as index:
        if action == "status":
            found = index.outdated(storage, sources)
            result["outdated"] = len(found.changed) + len(found.removed)
        else:
            result.update(index.refresh(storage, sources))
            for name in list(index.retrievers):
                index.catch_up(name, None, None)
        return {**result, **index.catalogue.counts(), "methods": _methods(index)}


def _methods(index: SearchIndex) -> dict[str, Any]:
    working = {name: {"available": True, **retriever.status()} for name, retriever in index.retrievers.items()}
    broken = {item.pop("method"): {"available": False, **item} for item in index.problems()}
    return {**working, **broken}


def _several(description: str) -> dict[str, Any]:
    return {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": r"\S"}, "description": description}


COMMANDS: list[Command] = [
    Command("search", "Find notes by words and, when it is switched on, by meaning.",
            arguments({
                "instance": text("Address of the instance you work in; by default only its notes are searched."),
                "query": text("What to find, in your own words."),
                "in": text("Search in the instance with this address instead."),
                "tree": text("Search in the instance with this address and all instances inside its folder."),
                "project": flag("Search in all instances that are visible from yours."),
                "type": _several("Only notes of these types."),
                "folder": _several("Only notes in these folders, relative to their instance."),
                "depth": {"type": "integer", "minimum": 0, "maximum": _MAX_DEPTH,
                          "description": "Also return notes that are at most this many links away; 0 by default."},
                "limit": {"type": "integer", "minimum": 1, "maximum": _MAX_LIMIT,
                          "description": f"At most this many results; {_DEFAULT_LIMIT} by default."},
                "archive": flag("Search closed works too."),
            }, ["instance", "query"]), _search, positional=("instance", "query")),
    Command("index", "Show the state of the search index, update or rebuild it, or download the local search model.",
            arguments({"action": {"enum": ["status", "sync", "rebuild", "fetch-model"], "type": "string",
                                  "description": "status (default), sync: index everything now, rebuild: start from "
                                  "nothing, fetch-model: download the model for semantic search."}}),
            _index, positional=("action",)),
]
