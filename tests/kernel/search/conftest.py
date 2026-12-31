"""Projects with notes and an embedder that needs neither a model nor the network."""

from __future__ import annotations

from pathlib import Path

import pytest

from flowkit.kernel import api
from flowkit.kernel.search import optional
from flowkit.kernel.search.api import SearchParts

CONCEPTS = ({"задержка", "опоздание", "latency", "delay"}, {"суп", "борщ", "soup"}, {"часы", "clock", "время"})


class FakeEmbedder:
    """Counts words of a few concepts, so that a paraphrase gets the same vector."""

    max_tokens = 512
    pace = None

    def __init__(self, identifier: str = "fake-1", concepts=CONCEPTS) -> None:
        self.id = identifier
        self.dim = len(concepts)
        self.concepts = concepts
        self.embedded: list[str] = []
        self.fail_after: int | None = None

    def _vector(self, text: str) -> list[float]:
        words = [word.strip(".,>#").lower() for word in text.split()]
        return [float(sum(word in concept for word in words)) for concept in self.concepts]

    def embed_documents(self, texts):
        if self.fail_after is not None and len(self.embedded) >= self.fail_after:
            raise KeyboardInterrupt
        self.embedded += texts
        return [self._vector(text) for text in texts]

    def embed_query(self, text):
        return self._vector(text)


@pytest.fixture
def parts(monkeypatch) -> SearchParts:
    """The registry of every kernel made in the test; changes to it are kept between commands."""
    registry = api.default_parts()
    monkeypatch.setattr(api, "default_parts", lambda: registry)
    return registry


@pytest.fixture
def embedder(parts) -> FakeEmbedder:
    """Semantic search with the fake embedder."""
    fake = FakeEmbedder()
    parts.embedders["local"] = lambda context: fake
    return fake


class FakeReranker:
    """Prefers the texts with a given word and remembers what it read."""

    id = "fake-reranker"

    def __init__(self, wanted: str) -> None:
        self.wanted = wanted
        self.read: list[tuple[str, list[str]]] = []

    def scores(self, query, texts):
        self.read.append((query, list(texts)))
        return [float(self.wanted in text) for text in texts]


@pytest.fixture
def reranker(parts) -> FakeReranker:
    """Careful search with the fake reranker, which likes the word ``gold``."""
    fake = FakeReranker("gold")
    parts.reranker = lambda context: fake
    return fake


@pytest.fixture
def without(monkeypatch):
    """Pretend that optional packages are not installed."""
    def hide(*names: str) -> None:
        monkeypatch.setattr(optional, "find_spec", lambda name: None if name in names else object())
    return hide


@pytest.fixture
def one(sample):
    """A project with the sample instance ``a``."""
    sample.ok("connect", extension="sample", folder="a")
    return sample


@pytest.fixture
def nested(one, make_extension):
    """Instances ``a``, ``a.inner`` inside it and ``b`` of another extension."""
    one.ok("connect", extension="sample", folder="a/inner")
    one.ok("install", source=str(make_extension("second-src", id="second")))
    one.ok("connect", extension="second", folder="b")
    return one


@pytest.fixture
def note():
    """Write a file and register it."""
    def add(workspace, instance: str, path: str, text: str, **fields) -> None:
        workspace.write(f"{instance.replace('.', '/')}/{path}", text)
        workspace.ok("register", instance=instance, paths=[path], **fields)
    return add


@pytest.fixture
def find():
    """Search and return the references found."""
    def run(workspace, query: str, instance: str = "a", **args) -> list[str]:
        return [item["ref"] for item in workspace.ok("search", human=False, instance=instance, query=query,
                                                     **args)["results"]]
    return run


@pytest.fixture
def index_folder(sample) -> Path:
    """Where the index lies."""
    return sample.root / ".flowkit/index"
