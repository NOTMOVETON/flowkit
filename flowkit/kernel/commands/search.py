"""Commands of the search area."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Sequence

from ..search.api import Request, choose_model, fetch
from ..storage.api import Change
from .base import Command, arguments, flag, text
from .consent import ask
from .search_models import model_hint, pending
from .storage import open_storage

if TYPE_CHECKING:
    from ..api import Kernel

_MAX_DEPTH = 8
_MAX_LIMIT = 100
_DEFAULT_LIMIT = 20
_MAX_ALSO = 5


def setup(kernel: Kernel) -> None:
    """Join the kernel: search follows every registered change."""
    def follow(changes: Sequence[Change]) -> tuple[()]:
        kernel.search.follow(changes)
        return ()

    kernel.change_observers.append(follow)


def _search(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    storage = open_storage(kernel)
    acting = storage.project.instance(args["instance"]) if "instance" in args else None
    result = kernel.search.search(storage, Request(
        args["query"], acting, also=tuple(args.get("also", ())), within=args.get("in"), tree=args.get("tree"),
        whole=args.get("project", False), types=tuple(args.get("type", ())), folders=tuple(args.get("folder", ())),
        depth=args.get("depth", 0), limit=args.get("limit", _DEFAULT_LIMIT), archive=args.get("archive", False),
        careful=args.get("careful", False)))
    return {**result, **model_hint(kernel)}


def _index(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    action = args.get("action", "status")
    storage = open_storage(kernel)
    if action == "status":
        return kernel.search.status(storage)
    return kernel.search.update(storage, rebuild=action == "rebuild", seconds=args.get("seconds"))


def _fetch_model(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    context, reranker = kernel.search_context(), args.get("reranker", False)
    model = context.parts.reranker_model if reranker else choose_model(
        context.parts.models, context.config.model, by_project="model" in context.config.decided_by_project)
    folder = model.folder(context.models_folder)
    if not model.is_fetched(context.models_folder):
        purpose = "Careful search" if reranker else "Search by meaning"
        ask(kernel, f"Download the search model. {purpose} runs its files on this computer",
            {"model": model.name, "licence": model.licence, "size": f"{model.megabytes} MB", "from": model.url,
             "folder": folder})
    return {"model": model.name, "fetched": fetch(model, context.models_folder), "folder": str(folder),
            **({} if reranker else pending(kernel))}


def _several(description: str) -> dict[str, Any]:
    return {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": r"\S"}, "description": description}


COMMANDS: tuple[Command, ...] = (
    Command("search", "Find notes by words and, when it is switched on, by meaning. Give the question as query and two "
            "or three other formulations in also. The first hits show the notes they are linked with; when the answer "
            "is not in a good hit itself, read those.",
            arguments({
                "instance": text("Address of the instance you work in; by default only its notes are searched. Without "
                                 "it every instance of the project is searched."),
                "query": text("What to find: the question as it was asked."),
                "also": {**_several("The same question in other words, two or three times: first in the exact terms an "
                                    "expert would use, in Russian and in English where the terms differ. A note that "
                                    "several of them find rises. This finds far more than the question alone."),
                         "maxItems": _MAX_ALSO},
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
                "careful": flag("Let a second model read the best hits and reorder them. Takes a few seconds of all "
                                "allowed threads, so use it when an ordinary search with several formulations did "
                                "not bring the right note to the top."),
            }, ["query"]), _search, positional=("instance", "query")),
    Command("index", "Show the state of the search index, update or rebuild it, with the vectors for search by "
            "meaning.",
            arguments({"action": {"enum": ["status", "sync", "rebuild"], "type": "string",
                                  "description": "status (default), sync: index everything now, rebuild: start from "
                                  "nothing."},
                       "seconds": {"type": "integer", "minimum": 1,
                                   "description": "Stop computing vectors for search by meaning after this time; "
                                   "another sync goes on. Without it everything is computed."}}),
            _index, positional=("action",)),
    Command("fetch-model", "Download the model for search by meaning on this computer.",
            arguments({"reranker": flag("Download the model of careful search instead.")}), _fetch_model, "human",
            "optional"),
)
