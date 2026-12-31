"""Commands of the search area."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..search.api import Request
from ..storage.api import Change
from .base import Command, arguments, flag, text
from .storage import open_storage

if TYPE_CHECKING:
    from ..api import Kernel

_MAX_DEPTH = 8
_MAX_LIMIT = 100
_DEFAULT_LIMIT = 20


def setup(kernel: Kernel) -> None:
    """Join the kernel: search follows every registered change."""
    def follow(change: Change) -> None:
        kernel.search.follow(change)

    kernel.change_observers.append(follow)


def _search(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    storage = open_storage(kernel)
    return kernel.search.search(storage, Request(
        args["query"], storage.project.instance(args["instance"]), within=args.get("in"), tree=args.get("tree"),
        whole=args.get("project", False), types=tuple(args.get("type", ())), folders=tuple(args.get("folder", ())),
        depth=args.get("depth", 0), limit=args.get("limit", _DEFAULT_LIMIT), archive=args.get("archive", False)))


def _index(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    action = args.get("action", "status")
    if action == "fetch-model":
        return kernel.search.fetch_model()
    storage = open_storage(kernel)
    if action == "status":
        return kernel.search.status(storage)
    return kernel.search.update(storage, rebuild=action == "rebuild")


def _several(description: str) -> dict[str, Any]:
    return {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": r"\S"}, "description": description}


COMMANDS: tuple[Command, ...] = (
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
                          "description": "Also return notes that are at most this many links away, wherever "
                          "the links lead; 0 by default."},
                "limit": {"type": "integer", "minimum": 1, "maximum": _MAX_LIMIT,
                          "description": f"At most this many results; {_DEFAULT_LIMIT} by default."},
                "archive": flag("Search closed works too."),
            }, ["instance", "query"]), _search, positional=("instance", "query")),
    Command("index", "Show the state of the search index, update or rebuild it, or download the local search model.",
            arguments({"action": {"enum": ["status", "sync", "rebuild", "fetch-model"], "type": "string",
                                  "description": "status (default), sync: index everything now, rebuild: start from "
                                  "nothing, fetch-model: download the model for semantic search."}}),
            _index, positional=("action",)),
)
