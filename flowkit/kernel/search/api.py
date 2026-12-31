"""The public side of search: the service, its replaceable parts and the data they exchange.

Other areas import only this module and use ``kernel.search``, a :class:`SearchService`. A whole
new search takes the place of the default one as ``kernel.services.search``. A single part is
replaced by registering another object under its name in :class:`SearchParts`; the pipeline and
the other parts do not change.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Collection, Mapping, Protocol, Sequence

from ..config import SearchConfig
from ..io.kept import Kept
from ..project.tree import Instance
from ..storage.api import Change, StorageService

from .models import FORMER_DEFAULT, LocalModel, ModelFiles, choose_model, fetch

if TYPE_CHECKING:
    from .catalogue import Catalogue

__all__ = ["FORMER_DEFAULT", "Chunk", "Chunker", "Document", "DocumentSource", "Embedder", "EmbedderFactory", "Hit",
           "IndexedDocument", "Key", "LocalModel", "ModelFiles", "Request", "Reranker", "RerankerFactory", "Retriever",
           "RetrieverFactory", "SearchContext", "SearchFactory", "SearchParts", "SearchService", "Waiting",
           "choose_model", "fetch"]


@dataclass(frozen=True)
class Key:
    """What identifies a document: its source, the address of its instance and its id there."""

    source: str
    address: str
    id: str


@dataclass(frozen=True)
class Document:
    """One text to index.

    ``path`` is relative to the project, ``folder`` to the instance. ``version`` changes whenever
    anything here does. ``text`` is ``None`` for content that cannot be searched, such as a picture:
    the index remembers it only to skip it next time.
    """

    key: Key
    path: str
    type: str
    folder: str
    title: str
    text: str | None
    version: str
    edition: int | None = None
    about: str | None = None


@dataclass(frozen=True)
class Chunk:
    """A part of a document that is found as a whole.

    ``text`` is an exact piece of the document. ``context`` tells what the piece belongs to: the
    title, the headings above it and, for the first chunk, what the document is about. The other chunks have that in
    ``about``: it belongs to the meaning of each, but its words are found once for a document.
    """

    heading: str
    context: str
    text: str
    about: str = ""

    @property
    def content(self) -> str:
        """The text to turn into a vector."""
        about = f"\n{self.about}" if self.about else ""
        return f"{self.context}{about}\n\n{self.text}".strip()

    @property
    def digest(self) -> str:
        """Identifies the content, so that an unchanged chunk keeps its vector."""
        return hashlib.sha256(self.content.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class IndexedDocument:
    """A document in the index with the ids of its chunks."""

    id: int
    document: Document
    chunks: Mapping[int, Chunk]


@dataclass(frozen=True)
class Hit:
    """The best chunk of one document. Scores of different retrievers cannot be compared.

    ``coverage`` can: it tells which share of the query the document answers, from 0 to 1, and a little
    more for a document that must not be missed. A retriever that looks at the query as a whole leaves it at 1.
    """

    document: int
    chunk: int
    score: float
    coverage: float = 1.0


@dataclass(frozen=True)
class Waiting:
    """Delayed work: how many chunks a retriever does not know yet and, if it can tell, the seconds that takes."""

    chunks: int = 0
    seconds: float | None = None


class DocumentSource(Protocol):
    """Where documents come from. With ``archive`` it is used only when closed material is asked for."""

    name: str
    archive: bool

    def listing(self, storage: StorageService) -> Mapping[str, Mapping[str, str]]:
        """Return the version of every document by address and id, without reading the texts.

        An instance that cannot be read now is left out, and its documents stay in the index.
        """

    def load(self, storage: StorageService, address: str, document_id: str) -> Document | None:
        """Read one listed document; ``None`` when it is gone."""


class Chunker(Protocol):
    """Splits documents. ``id`` names the rules; the index is rebuilt when it changes."""

    id: str

    def split(self, document: Document) -> list[Chunk]:
        """Split a document with text into at least one chunk."""


class Embedder(Protocol):
    """Turns texts into vectors.

    ``id`` covers everything that influences the vectors: backend, model, revision and prefixes.
    ``dim`` is ``None`` until it is known. Texts longer than ``max_tokens`` are cut by the caller. ``pace`` is the
    number of seconds one text takes, or ``None`` when nobody can tell beforehand.
    """

    id: str
    dim: int | None
    max_tokens: int
    pace: float | None

    def embed_documents(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        """Return one vector for each text to be found."""

    def embed_query(self, text: str) -> Sequence[float]:
        """Return the vector of a question."""


class Reranker(Protocol):
    """Reads the query together with each text, which is slow and more exact than comparing vectors."""

    id: str

    def scores(self, query: str, texts: Sequence[str]) -> Sequence[float]:
        """Return one number for each text: the larger, the better it answers the query."""


class Retriever(Protocol):
    """One way to find documents. It keeps its own tables or files next to the shared catalogue.

    ``update`` and ``remove`` run inside a transaction of the catalogue and must be quick.
    Slow work belongs to ``catch_up``. A retriever that can be unavailable misses updates, so it must
    derive what it lacks from the catalogue there.
    """

    name: str

    def update(self, document: IndexedDocument) -> None:
        """Take in a new or changed document. Its previous chunks were removed before."""

    def remove(self, document_id: int) -> None:
        """Forget a document whose chunks are still in the catalogue."""

    def catch_up(self, documents: Collection[int] | None, seconds: float | None) -> None:
        """Do delayed work for the given documents, or for all of them and tidy up. Stop soon after ``seconds``."""

    def waiting(self, documents: Collection[int] | None) -> Waiting:
        """Tell how much delayed work is left for the given documents, or for all of them."""

    def query(self, text: str, documents: Collection[int], limit: int) -> list[Hit]:
        """Return at most ``limit`` of the given documents, the best first."""

    def status(self) -> dict[str, Any]:
        """Describe the retriever for a person."""


@dataclass(frozen=True)
class SearchContext:
    """What the parts are built from.

    ``models_folder`` holds downloaded models of the user, and ``secret`` returns the text of a secret by its name, or
    ``None`` when it is missing. Whatever is costly to make and worth keeping between the commands of one process
    belongs into ``kept``. ``progress`` is told how many of all chunks a long update has done and, if known, how many
    seconds are left; it may end the work by raising a ``KernelError``.
    """

    config: SearchConfig
    parts: SearchParts
    models_folder: Path
    environ: Mapping[str, str]
    secret: Callable[[str], str | None] = lambda name: None
    kept: Kept = field(default_factory=Kept)
    progress: Callable[[int, int, float | None], None] = lambda done, total, seconds: None


# A factory raises ``KernelError`` when the part cannot be used now. Search then goes on without it
# and shows the message together with ``details["enable"]``, the command that helps.
RetrieverFactory = Callable[["Catalogue", SearchContext], Retriever]
EmbedderFactory = Callable[[SearchContext], Embedder]
RerankerFactory = Callable[[SearchContext], Reranker]


@dataclass
class SearchParts:
    """The registry of one kernel. ``embedders`` are chosen by ``search.semantic``, ``models`` by ``search.model``.

    ``reranker`` is used only for a search that asks for it; ``reranker_model`` is what it needs on this machine.
    """

    sources: dict[str, DocumentSource]
    retrievers: dict[str, RetrieverFactory]
    embedders: dict[str, EmbedderFactory]
    models: dict[str, LocalModel]
    chunker: Chunker
    reranker: RerankerFactory
    reranker_model: ModelFiles


@dataclass(frozen=True)
class Request:
    """A question asked from the instance ``acting``, or from none.

    It is looked for in this instance unless one of the others is chosen: ``within`` is the
    address of another instance, ``tree`` that of one to search with all inside its folder, and
    ``whole`` means every visible instance. Without an acting instance every instance is searched and
    nothing is hidden, because visibility restricts what an instance sees. Types, folders and this
    choice narrow only direct hits; ``depth`` tells how many links to follow from them.

    ``also`` holds other formulations of the question; a note that several of them find rises. ``careful`` lets
    the reranker reorder the best hits.
    """

    text: str
    acting: Instance | None
    also: tuple[str, ...] = ()
    within: str | None = None
    tree: str | None = None
    whole: bool = False
    types: tuple[str, ...] = ()
    folders: tuple[str, ...] = ()
    depth: int = 0
    limit: int = 20
    archive: bool = False
    careful: bool = False

    @property
    def queries(self) -> tuple[str, ...]:
        """All different formulations, the question itself first."""
        return tuple(dict.fromkeys((self.text, *self.also)))


class SearchService(Protocol):
    """Search in one project."""

    def search(self, storage: StorageService, request: Request) -> dict[str, Any]:
        """Return the found notes, the closest and best first, and what limited the search."""

    def follow(self, changes: Sequence[Change]) -> None:
        """Take in the registered changes of one command. A failure is not reported: the next search finds
        what was missed."""

    def status(self, storage: StorageService) -> dict[str, Any]:
        """Describe the index and how much of it is outdated."""

    def update(self, storage: StorageService, *, rebuild: bool = False, seconds: float | None = None) -> dict[str, Any]:
        """Index everything now, with ``rebuild`` from nothing, and describe the result.

        Work that takes long stops soon after ``seconds``, and the result tells how much still waits.
        """


# Opens the search of the project at a path. The settings are read only when they are needed.
SearchFactory = Callable[[Path, Callable[[], SearchContext]], SearchService]
