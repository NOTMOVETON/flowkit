"""Local search models: what is known about them and how their files get to this machine."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from http.client import HTTPException
from pathlib import Path
import shutil
from tempfile import mkdtemp
from types import MappingProxyType
from typing import Literal, Mapping
from urllib.request import Request, urlopen

from ..errors import KernelError

# The presets of ``search.model``. The first was the default before EmbeddingGemma-2.
FORMER_DEFAULT = "multilingual-e5-small"
DEFAULT_MODEL = "embeddinggemma-2"
_BLOCK = 1024 * 1024
_TIMEOUT = 60


@dataclass(frozen=True)
class ModelFiles:
    """An ONNX model that can be downloaded without an account. ``files`` maps names to their SHA-256.

    Files are taken from ``url`` followed by the name, so the address must name a fixed revision.
    ``tokenizer.json`` must be among them. ``megabytes`` is the size of the download.
    """

    name: str
    revision: str
    url: str
    licence: str
    megabytes: int
    files: Mapping[str, str]
    weights: str
    max_tokens: int

    def folder(self, models: Path) -> Path:
        """Return where the files of this revision lie."""
        return models / f"{self.name.replace('/', '--')}@{self.revision[:12]}"

    def is_fetched(self, models: Path) -> bool:
        """Tell whether all files are there. The folder appears only when they are complete."""
        return all((self.folder(models) / name).is_file() for name in self.files)


@dataclass(frozen=True)
class LocalModel(ModelFiles):
    """A model that turns texts into vectors of ``dim`` numbers.

    ``pooling`` tells how: ``mean`` of all tokens, ``first`` token, or ``ready`` when the graph has an output
    ``sentence_embedding``. ``pace`` is how many seconds one part of a note took with four threads of a laptop
    processor of 2024; it serves as an estimate until this machine has embedded something itself.
    """

    dim: int
    pooling: Literal["mean", "first", "ready"]
    pace: float
    query_prefix: str = ""
    document_prefix: str = ""

    @property
    def id(self) -> str:
        """Names everything that influences the vectors."""
        return f"local:{self.name}@{self.revision[:12]}:{self.query_prefix}|{self.document_prefix}"


def _hub(repository: str, revision: str) -> str:
    return f"https://huggingface.co/{repository}/resolve/{revision}/"


_GEMMA = "ichorid/embeddinggemma-2-mini-ru-en-nl-ONNX"
_GEMMA_REVISION = "adbdab40d804d5fb4c5287c4915eb84def1e70e5"
# google/embeddinggemma-2 as exported by onnx-community, cut by a third party to its text part and to the tokens of
# Russian, English and Dutch. All its token rows and the last 158 MB of weights were found unchanged in that export.
GEMMA = LocalModel(
    name=_GEMMA, revision=_GEMMA_REVISION, url=_hub(_GEMMA, _GEMMA_REVISION), licence="Apache-2.0", megabytes=232,
    files={
        "tokenizer.json": "35658dead2e1f34cc93a1d6e498e416da2e445743d2836d215d1905eb3743ea1",
        "onnx/model_quantized_acc4.onnx": "312a40106c1274e0719c350f00a6b8ab10b5b5f5b8572124ee936ac7e2079393",
        "onnx/model_quantized.onnx_data": "40f2e0d8570038a731e81e4201b88e4f13e7fcce876cf1dfbe6e56c2bd101183",
    },
    weights="onnx/model_quantized_acc4.onnx", max_tokens=512, dim=768, pooling="ready", pace=0.22,
    query_prefix="task: search result | query: ", document_prefix="title: none | text: ")

_GEMMA_FULL = "onnx-community/embeddinggemma-2-ONNX"
_GEMMA_FULL_REVISION = "daa72c51243991dfcaf9f9137d2c573d8f7790c0"
GEMMA_FULL = LocalModel(
    name=_GEMMA_FULL, revision=_GEMMA_FULL_REVISION, url=_hub(_GEMMA_FULL, _GEMMA_FULL_REVISION),
    licence="Apache-2.0", megabytes=346,
    files={
        "tokenizer.json": "4d777ef5bdc1aa36227abdfb77c3e49e7b9c892d16e1b6bda41c393504828be4",
        "onnx/model_quantized.onnx": "d06edd601f851c633a2519304cbeb8dc6170d7ceb61b436625c17fb9b6e74953",
        "onnx/model_quantized.onnx_data": "278a7ff1248c3618e4bd11a607fc54f7bdc7778854230f3956d3f86bd9db4f3b",
    },
    weights="onnx/model_quantized.onnx", max_tokens=512, dim=768, pooling="ready", pace=0.32,
    query_prefix="task: search result | query: ", document_prefix="title: none | text: ")

# The int8 export of the original weights that also runs well on processors without VNNI.
_E5_REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
E5_SMALL = LocalModel(
    name="intfloat/multilingual-e5-small", revision=_E5_REVISION,
    url=_hub("Xenova/multilingual-e5-small", _E5_REVISION), licence="MIT", megabytes=136,
    files={
        "config.json": "cb99455288675345e1a4f411438d5d0adbba5fbd3a67ea4fb03c015433b996c1",
        "special_tokens_map.json": "d05497f1da52c5e09554c0cd874037a083e1dc1b9cfd48034d1c717f1afc07a7",
        "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
        "tokenizer_config.json": "a1d6bc8734a6f635dc158508bef000f8e2e5a759c7d92f984b2c86e5ff53425b",
        "onnx/model_quantized.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    },
    weights="onnx/model_quantized.onnx", max_tokens=512, dim=384, pooling="mean", pace=0.024,
    query_prefix="query: ", document_prefix="passage: ")

PRESETS: Mapping[str, LocalModel] = MappingProxyType({
    DEFAULT_MODEL: GEMMA, "embeddinggemma-2-full": GEMMA_FULL, FORMER_DEFAULT: E5_SMALL})

_RERANKER = "sshalimov04/ru-reranker-edge-150m"
_RERANKER_REVISION = "aa7d003322b1372533e754d6e24ee85daafffa4f"
RERANKER = ModelFiles(
    name=_RERANKER, revision=_RERANKER_REVISION, url=_hub(_RERANKER, _RERANKER_REVISION), licence="Apache-2.0",
    megabytes=156,
    files={
        "tokenizer.json": "01d68bb0e1ca8f6475e25eadd6bf2e88fa841db28d31e5a08c1a558e6b09d3e2",
        "onnx/model_quantized.onnx": "6e61871cb47540a5636daf1afc85bba310d2e3d88991bd0bb35a92b8e7df61b4",
    },
    weights="onnx/model_quantized.onnx", max_tokens=512)


def choose_model(models: Mapping[str, LocalModel], name: str | None, *, by_project: bool = False) -> LocalModel:
    """Return the configured model: a preset, also under the name of its model.

    ``by_project`` tells that ``flowkit.yaml`` names it, so that the mistake is looked for there.
    """
    chosen = name or DEFAULT_MODEL
    model = models.get(chosen) or next((item for item in models.values() if item.name == chosen), None)
    if model is None:
        where = ", which flowkit.yaml names under search.model" if by_project else ""
        raise KernelError("unknown_model", f"FlowKit knows no local search model {chosen!r}{where}. Choose one of: "
                          f"{', '.join(sorted(models))}.", model=chosen, known=sorted(models))
    return model


def fetch(model: ModelFiles, models: Path) -> bool:
    """Download a model; return ``False`` when it was already there."""
    if model.is_fetched(models):
        return False
    models.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = Path(mkdtemp(prefix=".fetch-", dir=models))
    try:
        for name, digest in model.files.items():
            _download(model.url + name, temporary / name, digest)
        target = model.folder(models)
        if target.exists() and not model.is_fetched(models):
            shutil.rmtree(target)
        try:
            temporary.rename(target)
        except OSError:
            if not model.is_fetched(models):  # Otherwise another process was faster.
                raise
    finally:
        shutil.rmtree(temporary, ignore_errors=True)
    return True


def _download(url: str, target: Path, digest: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    actual = hashlib.sha256()
    try:
        with urlopen(Request(url, headers={"User-Agent": "flowkit"}), timeout=_TIMEOUT) as answer, \
                target.open("wb") as stream:
            while block := answer.read(_BLOCK):
                actual.update(block)
                stream.write(block)
    except (OSError, HTTPException, ValueError) as exc:
        raise KernelError("model_download_failed", f"Cannot download {url}: {exc}", url=url) from exc
    if actual.hexdigest() != digest:
        raise KernelError("model_download_failed", f"{url} does not have the expected content.", url=url)
