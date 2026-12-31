"""Answer one search: refresh the index, find directly, follow links, describe the results."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..io.paths import join
from ..project.tree import Instance
from ..storage.refs import Ref
from ..storage.service import Storage
from .api import Hit, Key
from .fragments import fragment
from .fusion import Fused, fuse
from .graph import expand, neighbours, notes_in
from .index import SearchIndex
from .normalize import Normalizer
from .notes import NOTES
from .scope import reachable

_TOP = 50
# How long one search may go on computing vectors that are missing. The rest waits for the next one.
_CATCH_UP_SECONDS = 2.0


@dataclass(frozen=True)
class Request:
    """A question asked from the instance ``acting``. Scope, types and folders narrow only direct hits."""

    text: str
    acting: Instance
    scope: tuple[Instance, ...]
    types: frozenset[str] = frozenset()
    folders: frozenset[str] = frozenset()
    depth: int = 0
    limit: int = 20
    archive: bool = False


def search(index: SearchIndex, storage: Storage, request: Request) -> dict[str, Any]:
    """Return the found notes, the closest and best first, and what limited the search."""
    sources = [source for source in index.context.parts.sources.values() if request.archive or not source.archive]
    index.refresh(storage, sources)
    addresses = {instance.address for instance in request.scope}
    documents = index.catalogue.select({source.name for source in sources}, addresses, request.types, request.folders)
    rankings, waiting = _retrieve(index, request, documents)
    found: dict[Key, Fused] = {}
    for item in fuse(rankings):
        row = index.catalogue.document(item.document)
        found[Key(row["source"], row["address"], row["name"])] = item
    ways = _follow(storage, list(found), request)
    describe = _Describer(index, storage, request)
    result: dict[str, Any] = {
        "instance": request.acting.address, "searched": sorted(addresses),
        "results": [describe.note(key, way, found.get(key)) for key, way in list(ways.items())[:request.limit]],
        "truncated": len(ways) > request.limit, "methods": list(rankings)}
    if index.unavailable:
        result["unavailable"] = index.problems()
    if waiting:
        result["waiting"] = {"chunks": waiting, "message": "Semantic search does not know all texts yet. Search again "
                             "or run: flowkit index sync"}
    unreadable = [{"instance": address, "code": error.code, "message": error.message}
                  for address, error in storage.maps.errors.items() if address in addresses]
    if unreadable:
        result["unreadable"] = unreadable
    return result


def _retrieve(index: SearchIndex, request: Request, documents: set[int]) -> tuple[dict[str, list[Hit]], int]:
    """Ask every retriever that works; one that fails is reported and left out."""
    rankings, waiting = {}, 0
    # One more than the limit shows whether something was left out.
    top = max(_TOP, request.limit + 1)
    for name in list(index.retrievers):
        left = index.catch_up(name, documents, _CATCH_UP_SECONDS)
        if left is None:
            continue
        hits = index.query(name, request.text, documents, top)
        if hits is not None:
            rankings[name] = hits
            waiting += left
    return rankings, waiting


def _follow(storage: Storage, found: list[Key], request: Request) -> dict[Key, tuple[Key, ...]]:
    """Add linked notes, also of other instances that are visible from the acting one.

    Documents of other sources have no links.
    """
    depth = request.depth
    linked = neighbours(storage, notes_in(storage, reachable(storage.project, request.acting))) if (
        depth and found) else {}
    return expand(found, {Key(NOTES, *note): [Key(NOTES, *other) for other in others]
                          for note, others in linked.items()}, depth)


class _Describer:
    """Turns found notes into the form of the answer."""

    def __init__(self, index: SearchIndex, storage: Storage, request: Request) -> None:
        self._catalogue = index.catalogue
        self._storage = storage
        self._acting = request.acting.address
        self._normalizer = Normalizer()
        self._terms = frozenset(self._normalizer.query_terms(request.text))

    def note(self, key: Key, way: tuple[Key, ...], direct: Fused | None) -> dict[str, Any]:
        """Describe one result. ``via`` names the notes between the direct hit, included, and this one."""
        place = {"distance": len(way), "via": [self._ref(step) for step in way]}
        if direct is None:
            return {**self._linked(key), "found_by": ["link"], **place}
        row = self._catalogue.document(direct.document)
        chunk = self._catalogue.chunk(direct.chunk)
        return {**self._about(key, row["edition"], row["path"], row["type"]),
                "fragment": self._fragment(chunk.text) or row["about"] or row["title"], "heading": chunk.heading,
                "found_by": list(direct.found_by), **place}

    def _linked(self, key: Key) -> dict[str, Any]:
        """Describe a note from its map: it may be a file without text."""
        content = self._storage.maps.all()[key.address]
        path = content.paths[key.id]
        entry = content.files[path]
        chunk = self._catalogue.first_chunk(key)
        text = entry.about or (self._fragment(chunk.text) if chunk else "")
        full = join(self._storage.project.instance(key.address).path, path)
        return {**self._about(key, entry.edition, full, entry.type), "fragment": text, "heading": ""}

    def _about(self, key: Key, edition: int | None, path: str, note_type: str) -> dict[str, Any]:
        return {"ref": self._ref(key), "edition": edition, "path": path, "type": note_type}

    def _ref(self, key: Key) -> str:
        return str(Ref(key.id, key.address).seen_from(self._acting))

    def _fragment(self, text: str) -> str:
        return fragment(text, self._terms, self._normalizer)
