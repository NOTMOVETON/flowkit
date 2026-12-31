"""Answer one search: refresh the index, find directly, follow links, describe the results."""

from __future__ import annotations

from typing import Any

from ..storage.api import StorageService
from .api import Hit, Key, Request, Waiting
from .careful import reorder
from .describe import Describer
from .fusion import Fused, fuse
from .graph import expand, neighbours, notes_in
from .index import SearchIndex
from .notes import NOTES
from .scope import Scope, reachable

_TOP = 50
# How long one search may go on computing vectors that are missing. The rest waits for the next one.
_CATCH_UP_SECONDS = 2.0


def search(index: SearchIndex, storage: StorageService, request: Request, scope: Scope) -> dict[str, Any]:
    """Return the found notes, the closest and best first, and what limited the search."""
    sources = [source for source in index.context.parts.sources.values() if request.archive or not source.archive]
    index.refresh(storage, sources)
    documents = index.catalogue.select({source.name for source in sources}, scope.addresses, scope.types,
                                       scope.folders)
    rankings = _retrieve(index, request, documents)
    items, careful = fuse(rankings), {}
    if request.careful:
        items, careful = reorder(index, request.text, items)
    with index.catalogue.reading():
        found: dict[Key, Fused] = {}
        for item in items:
            if index.catalogue.chunk(item.chunk):  # Else the note was registered again since it was found.
                row = index.catalogue.document(item.document)
                found[Key(row["source"], row["address"], row["name"])] = item
        ways = _follow(storage, list(found), request)
        shown = list(ways.items())[:request.limit]
        describe = Describer(index, storage, request, list(found), [key for key, _ in shown])
        results = [describe.note(key, way, found.get(key)) for key, way in shown]
    result: dict[str, Any] = {
        **({"instance": request.acting.address} if request.acting else {}), "searched": sorted(scope.addresses),
        "results": results, "truncated": len(ways) > request.limit, "methods": list(index.retrievers), **careful}
    if index.unavailable:
        result["unavailable"] = index.problems()
    result.update(unfinished(index.waiting(documents)))
    unreadable = [{"instance": address, "code": error.code, "message": error.message}
                  for address, error in storage.maps.errors.items() if address in scope.addresses]
    if unreadable:
        result["unreadable"] = unreadable
    return result


def unfinished(left: Waiting) -> dict[str, Any]:
    """Tell how many chunks search by meaning does not know yet, if any, and what finishes the job."""
    if not left.chunks:
        return {}
    lasts = "" if left.seconds is None else f", which takes {duration(left.seconds)}"
    return {"waiting": {"chunks": left.chunks, "message": "Search by meaning does not know these parts of notes yet; "
                        f"search by words does. Finish with: flowkit index sync{lasts}"}}


def duration(seconds: float) -> str:
    """Write an estimated time for a reader."""
    minutes = round(seconds / 60)
    return "less than a minute" if minutes < 1 else f"about {minutes} minute{'s' if minutes > 1 else ''}"


def _retrieve(index: SearchIndex, request: Request, documents: set[int]) -> list[dict[str, list[Hit]]]:
    """Ask every retriever that works for every formulation; one that fails is reported and left out."""
    rankings: list[dict[str, list[Hit]]] = [{} for _ in request.queries]
    # One more than the limit shows whether something was left out.
    top = max(_TOP, request.limit + 1)
    for name in list(index.retrievers):
        if not index.catch_up(name, documents, _CATCH_UP_SECONDS):
            continue
        answers = [index.query(name, query, documents, top) if name in index.retrievers else None
                   for query in request.queries]
        if name in index.retrievers:
            for ranking, hits in zip(rankings, answers):
                ranking[name] = hits or []
    return rankings


def _follow(storage: StorageService, found: list[Key], request: Request) -> dict[Key, tuple[Key, ...]]:
    """Add linked notes, also of other instances that are visible from the acting one.

    Documents of other sources have no links.
    """
    depth = request.depth
    linked = neighbours(storage, notes_in(storage, reachable(storage.project, request.acting))) if (
        depth and found) else {}
    return expand(found, {Key(NOTES, *note): [Key(NOTES, *other) for other in others]
                          for note, others in linked.items()}, depth)
