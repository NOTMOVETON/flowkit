"""Keep the index equal to its sources."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Collection, ContextManager, Iterable, Iterator

from ..errors import KernelError
from ..storage.api import StorageService
from .api import Document, DocumentSource, Hit, Key, Retriever, SearchContext, Waiting
from .catalogue import Catalogue, open_catalogue


@dataclass(frozen=True)
class Outdated:
    """What differs between the sources and the index."""

    changed: tuple[Key, ...]
    removed: tuple[Key, ...]


class SearchIndex:
    """The catalogue with the retrievers that work now. ``unavailable`` explains the others by name."""

    def __init__(self, catalogue: Catalogue, context: SearchContext) -> None:
        self.catalogue = catalogue
        self.context = context
        self.retrievers: dict[str, Retriever] = {}
        self.unavailable: dict[str, KernelError] = {}
        for name, build in context.parts.retrievers.items():
            try:
                self.retrievers[name] = build(catalogue, context)
            except KernelError as exc:
                self.unavailable[name] = exc

    def changing(self) -> ContextManager[None]:
        """Make several changes in one transaction, all or none."""
        return self.catalogue.writing()

    def put(self, document: Document) -> None:
        """Add a document or replace its previous version."""
        chunks = self.context.parts.chunker.split(document) if document.text is not None else []
        with self.catalogue.writing():
            self._remove(document.key)
            stored = self.catalogue.add(document, chunks)
            for retriever in self.retrievers.values():
                retriever.update(stored)

    def remove(self, key: Key) -> None:
        """Remove a document if the index has it."""
        with self.catalogue.writing():
            self._remove(key)

    def _remove(self, key: Key) -> None:
        number = self.catalogue.find(key)
        if number is not None:
            for retriever in self.retrievers.values():
                retriever.remove(number)
            self.catalogue.delete(number)

    def outdated(self, storage: StorageService, sources: Iterable[DocumentSource]) -> Outdated:
        """Compare versions without reading any text."""
        changed: list[Key] = []
        removed: list[Key] = []
        connected = set(storage.project.addresses.values())
        for source in sources:
            listing = source.listing(storage)
            indexed = self.catalogue.versions(source.name)
            changed += [Key(source.name, address, name) for address, versions in listing.items()
                        for name, version in versions.items() if indexed.get((address, name)) != version]
            # An instance that is connected but not listed cannot be read now. Its documents wait.
            removed += [Key(source.name, address, name) for address, name in indexed
                        if (name not in listing[address] if address in listing else address not in connected)]
        return Outdated(tuple(changed), tuple(removed))

    def refresh(self, storage: StorageService, sources: Collection[DocumentSource]) -> dict[str, int]:
        """Read what has changed since the last time, for example by ``git pull``."""
        found = self.outdated(storage, sources)
        by_name = {source.name: source for source in sources}
        for key in found.removed:
            self.remove(key)
        updated = removed = 0
        for key in found.changed:
            document = by_name[key.source].load(storage, key.address, key.id)
            if document is None:
                removed += self.catalogue.find(key) is not None
                self.remove(key)
            elif self.catalogue.version(key) != document.version:
                self.put(document)
                updated += 1
        return {"updated": updated, "removed": len(found.removed) + removed}

    def catch_up(self, name: str, documents: Collection[int] | None, seconds: float | None) -> bool:
        """Let a retriever do delayed work. A failure makes it unavailable and gives ``False``."""
        try:
            self.retrievers[name].catch_up(documents, seconds)
        except KernelError as exc:
            if exc.code == "cancelled":
                raise
            self._give_up(name, exc)
            return False
        return True

    def waiting(self, documents: Collection[int] | None) -> Waiting:
        """Add up the delayed work of all retrievers that work."""
        left = [item for item in (retriever.waiting(documents) for retriever in self.retrievers.values()) if item.chunks]
        known = [item.seconds for item in left if item.seconds is not None]
        return Waiting(sum(item.chunks for item in left), sum(known) if known and len(known) == len(left) else None)

    def query(self, name: str, text: str, documents: Collection[int], limit: int) -> list[Hit] | None:
        """Ask a retriever. A failure makes it unavailable and gives ``None``."""
        try:
            return self.retrievers[name].query(text, documents, limit)
        except KernelError as exc:
            self._give_up(name, exc)
            return None

    def _give_up(self, name: str, reason: KernelError) -> None:
        self.unavailable[name] = reason
        del self.retrievers[name]

    def problems(self) -> list[dict[str, Any]]:
        """Describe the retrievers that do not work, with the command that helps."""
        return [{"method": name, "code": exc.code, "message": exc.message,
                 **({"enable": exc.details["enable"]} if "enable" in exc.details else {})}
                for name, exc in self.unavailable.items()]


@contextmanager
def open_index(root: Path, context: SearchContext, *, busy_seconds: float = 15.0) -> Iterator[SearchIndex]:
    """Open the index of a project. Another chunker or set of retrievers starts it from nothing."""
    rules = ";".join((context.parts.chunker.id, *sorted(context.parts.retrievers)))
    with open_catalogue(root, rules, busy_seconds=busy_seconds) as catalogue:
        yield SearchIndex(catalogue, context)
