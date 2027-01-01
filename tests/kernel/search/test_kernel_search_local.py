"""Local models without any model: stand-ins take the place of the two libraries that load and run them."""

from __future__ import annotations

from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest

from flowkit.kernel import api
from flowkit.kernel.config import SearchConfig
from flowkit.kernel.search.api import SearchContext
from flowkit.kernel.search.embedders import local_embedder
from flowkit.kernel.search.models import LocalModel, ModelFiles

LETTERS = "abcdefgh"


class Tokenizer:
    """One token for every letter."""

    limit = 0

    @classmethod
    def from_file(cls, path: str) -> Tokenizer:
        assert Path(path).is_file()
        return cls()

    def no_padding(self) -> None:
        pass

    def enable_truncation(self, limit: int) -> None:
        self.limit = limit

    def encode(self, text: str, second: str | None):
        ids = [LETTERS.find(letter) + 1 for letter in text + (second or "")][:self.limit]
        return SimpleNamespace(ids=ids, attention_mask=[1] * len(ids), type_ids=[0] * len(ids))


class Session:
    """Turns every token into a vector with a one at its place, and counts how often it was loaded."""

    loaded: list[int] = []
    fed: list[dict] = []
    broken = False

    def __init__(self, path, options, providers) -> None:
        assert Path(path).is_file() and providers == ["CPUExecutionProvider"]
        Session.loaded.append(options.intra_op_num_threads)

    def get_inputs(self):
        return [SimpleNamespace(name="input_ids", shape=["batch", "length"]),
                SimpleNamespace(name="image_features", shape=["images", 7])]

    def run(self, outputs, feed):
        if Session.broken:
            raise RuntimeError("no such operator")
        Session.fed.append(feed)
        tokens = np.eye(len(LETTERS) + 1, dtype=np.float32)[feed["input_ids"][0]]
        if outputs == ["sentence_embedding"]:
            return [tokens.max(axis=0)[None]]
        return [tokens[None]]


@pytest.fixture
def libraries(monkeypatch, without):
    without()
    options = type("SessionOptions", (), {"add_session_config_entry": lambda self, key, value: None})
    for name, content in (("onnxruntime", {"InferenceSession": Session, "SessionOptions": options}),
                          ("tokenizers", {"Tokenizer": Tokenizer})):
        module = ModuleType(name)
        vars(module).update(content)
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.setattr(Session, "loaded", [])
    monkeypatch.setattr(Session, "fed", [])


@pytest.fixture
def local(one, parts, user, libraries):
    """Choose a model with the given pooling whose files are on this machine."""
    def choose(pooling: str = "mean", **changes):
        model = LocalModel("maker/tiny", "0" * 40, "https://example.org/", "MIT", 1,
                           {"tokenizer.json": "", "model.onnx": ""}, "model.onnx", 64, len(LETTERS) + 1, pooling, 0.5,
                           **changes)
        for name in model.files:
            (model.folder(user.models) / name).parent.mkdir(parents=True, exist_ok=True)
            (model.folder(user.models) / name).touch()
        parts.models["tiny"] = model
        one.ok("config", key="search.model", value="tiny")
        return model
    return choose


def search(workspace, query: str, **args):
    return api.dispatch("search", {"instance": "a", "query": query}, session="s", root=workspace.root, **args)


@pytest.mark.parametrize("pooling, vector", [("mean", [0, 2 / 3, 1 / 3]), ("first", [0, 0, 1]), ("ready", [0, 1, 1])])
def test_each_pooling_makes_its_own_vectors(user, parts, local, pooling, vector):
    local(pooling)
    embedder = local_embedder(SearchContext(SearchConfig(model="tiny"), parts, user.models, {}))
    [found] = embedder.embed_documents(["baa"])
    assert found[:3].tolist() == pytest.approx(vector) and embedder.pace == 0.5
    assert Session.fed[-1]["image_features"].shape == (0, 7), "A model that also sees pictures gets none"


def test_prefixes_and_the_token_limit_are_kept(one, note, local):
    local(query_prefix="h", document_prefix="g")
    note(one, "a", "n.md", "a" * 200)
    search(one, "b")
    document, query = (feed["input_ids"][0].tolist() for feed in Session.fed)
    assert document[0] == LETTERS.index("g") + 1 and len(document) == 64
    assert query == [LETTERS.index("h") + 1, LETTERS.index("b") + 1]


def test_a_process_that_keeps_things_loads_the_model_once(one, note, local):
    local()
    one.ok("config", key="search.threads", value=2)
    note(one, "a", "n.md", "abc")
    search(one, "a")
    search(one, "a")
    assert Session.loaded == [2, 2], "Every command of its own loads it"
    kept = api.Kept()
    for query in "aab":
        assert search(one, query, kept=kept)["ok"]
    assert Session.loaded == [2, 2, 2]


def test_a_command_without_vectors_to_compute_loads_nothing(one, note, local):
    local()
    note(one, "a", "n.md", "abc")
    one.ok("index")
    one.ok("status")
    assert Session.loaded == []


def test_a_model_that_fails_leaves_search_by_words(one, note, local, monkeypatch):
    local()
    note(one, "a", "n.md", "abc")
    monkeypatch.setattr(Session, "broken", True)
    result = search(one, "abc")
    assert [item["ref"] for item in result["results"]] == ["n"]
    assert result["unavailable"][0]["code"] == "embedding_failed" and "no such operator" in str(result["unavailable"])


def test_the_local_reranker_reads_the_question_with_each_text(one, note, parts, user, libraries, without):
    one.ok("config", key="search.semantic", value="off")
    note(one, "a", "n.md", "abc")
    model = parts.reranker_model = ModelFiles("maker/judge", "1" * 40, "https://example.org/", "MIT", 1,
                                              {"tokenizer.json": "", "model.onnx": ""}, "model.onnx", 64)

    def missing() -> tuple[str, str]:
        [found] = [item for item in one.ok("search", instance="a", query="abc", careful=True)["unavailable"]
                   if item["method"] == "careful"]
        return found["code"], found["enable"]
    fetch = "flowkit fetch-model --reranker"
    without("onnxruntime")
    code, both = missing()
    assert code == "semantic_not_installed" and both.startswith("uv pip install") and both.endswith(f" && {fetch}")
    without()
    assert missing() == ("model_not_fetched", fetch)
    for name in model.files:
        (model.folder(user.models) / name).parent.mkdir(parents=True, exist_ok=True)
        (model.folder(user.models) / name).touch()
    without("onnxruntime")
    assert missing() == ("semantic_not_installed", both.removesuffix(f" && {fetch}"))
    without()

    class Judge(Session):
        def run(self, outputs, feed):
            Session.fed.append(feed)
            return [np.array([[0.5]], dtype=np.float32)]
    sys.modules["onnxruntime"].InferenceSession = Judge
    result = one.ok("search", instance="a", query="abc", careful=True)
    assert result["careful"]["reranker"] == "maker/judge" and result["careful"]["read"] == 1
    assert len(Session.fed) == 1 and Session.fed[0]["input_ids"][0].tolist()[:3] == [1, 2, 3]
