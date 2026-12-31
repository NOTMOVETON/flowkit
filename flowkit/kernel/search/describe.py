"""Turn found notes into the form of the answer."""

from __future__ import annotations

from typing import Any, Sequence

from ..io.paths import join
from ..storage.api import Ref, StorageService
from .api import Key, Request
from .fragments import fragment
from .fusion import Fused
from .graph import Tie, notes_in, ties
from .index import SearchIndex
from .normalize import shared_normalizer
from .notes import NOTES
from .scope import reachable

# How many of the first hits show their links, how many each, and how much is told about the other end.
_LINKED_HITS = 5
_LINKS = 6
_ABOUT_LETTERS = 120


class Describer:
    """Describes the notes of one answer. ``found`` are all direct hits, the best first, ``shown`` the results."""

    def __init__(self, index: SearchIndex, storage: StorageService, request: Request, found: Sequence[Key],
                 shown: Sequence[Key]) -> None:
        self._catalogue = index.catalogue
        self._storage = storage
        self._acting = request.acting.address if request.acting else ""
        self._normalizer = shared_normalizer(index.context)
        asked = (request.text, *request.also)
        self._numbers = [asked.index(query) + 1 for query in request.queries]
        self._terms = [frozenset(self._normalizer.query_terms(query)) for query in request.queries]
        self._places = {(key.address, key.id): place for place, key in enumerate(found) if key.source == NOTES}
        self._shown = {(key.address, key.id) for key in shown if key.source == NOTES}
        hits = [(key.address, key.id) for key in found if key in shown and key.source == NOTES]
        self._links = ties(storage, hits, notes_in(storage, reachable(storage.project, request.acting))) if hits else {}
        self._open = set(hits[:_LINKED_HITS])

    def note(self, key: Key, way: tuple[Key, ...], direct: Fused | None) -> dict[str, Any]:
        """Describe one result. ``via`` names the notes between the direct hit, included, and this one."""
        place = {"distance": len(way), "via": [self._ref(step) for step in way]}
        if direct is None:
            return {**self._linked(key), "found_by": ["link"], **place}
        row = self._catalogue.document(direct.document)
        chunk = self._catalogue.chunk(direct.chunk)
        asked = {"formulations": [self._numbers[place] for place in direct.formulations]} if len(self._terms) > 1 else {}
        return {**self._about(key, row["edition"], row["path"], row["type"]),
                "fragment": self._fragment(chunk.text, direct.formulation) or row["about"] or row["title"],
                "heading": chunk.heading, "found_by": list(direct.found_by), **asked, **place,
                **self._links_of((key.address, key.id) if key.source == NOTES else None)}

    def _links_of(self, note: tuple[str, str] | None) -> dict[str, Any]:
        """Show the links of one of the first hits, those first that the question also finds, and count the others.

        Links to notes that the answer shows anyway come last and are not described again.
        """
        links = self._links.get(note, []) if note else []
        ordered = sorted(links, key=lambda tie: (tie.other in self._shown,
                                                 self._places.get(tie.other, len(self._places))))
        chosen = ordered[:_LINKS] if note in self._open else []
        left = len(links) - len(chosen)
        return {**({"links": [self._link(tie) for tie in chosen]} if chosen else {}),
                **({"more_links": left} if left else {})}

    def _link(self, tie: Tie) -> dict[str, Any]:
        address, name = tie.other
        content = self._storage.maps.all()[address]
        about = "" if tie.other in self._shown else " ".join((content.files[content.paths[name]].about or "").split())
        short = about if len(about) <= _ABOUT_LETTERS else about[:_ABOUT_LETTERS].rpartition(" ")[0] + "…"
        return {"relation": tie.relation, "to" if tie.outgoing else "from": self._ref(Key(NOTES, address, name)),
                **({"about": short} if short else {})}

    def _linked(self, key: Key) -> dict[str, Any]:
        """Describe a note from its map: it may be a file without text."""
        content = self._storage.maps.all()[key.address]
        path = content.paths[key.id]
        entry = content.files[path]
        chunk = self._catalogue.first_chunk(key)
        text = entry.about or (self._fragment(chunk.text, 0) if chunk else "")
        full = join(self._storage.project.instance(key.address).path, path)
        return {**self._about(key, entry.edition, full, entry.type), "fragment": text, "heading": ""}

    def _about(self, key: Key, edition: int | None, path: str, note_type: str) -> dict[str, Any]:
        return {"ref": self._ref(key), "edition": edition, "path": path, "type": note_type}

    def _ref(self, key: Key) -> str:
        return str(Ref(key.id, key.address).seen_from(self._acting))

    def _fragment(self, text: str, query: int) -> str:
        return fragment(text, self._terms[query], self._normalizer)
