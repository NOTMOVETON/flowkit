"""Local embedding models: what is known about them and how their files get to this machine."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from http.client import HTTPException
from pathlib import Path
import shutil
from tempfile import mkdtemp
from typing import Mapping
from urllib.request import Request, urlopen

from ..errors import KernelError

DEFAULT_MODEL = "intfloat/multilingual-e5-small"
_BLOCK = 1024 * 1024
_TIMEOUT = 60


@dataclass(frozen=True)
class LocalModel:
    """An ONNX sentence model with mean pooling. ``files`` maps names to their SHA-256.

    Files are taken from ``url`` followed by the name, so the address must name a fixed revision.
    """

    name: str
    revision: str
    url: str
    files: Mapping[str, str]
    weights: str
    dim: int
    max_tokens: int
    query_prefix: str = ""
    document_prefix: str = ""

    @property
    def id(self) -> str:
        """Names everything that influences the vectors."""
        return f"local:{self.name}@{self.revision[:12]}:{self.query_prefix}|{self.document_prefix}"

    def folder(self, models: Path) -> Path:
        """Return where the files of this revision lie."""
        return models / f"{self.name.replace('/', '--')}@{self.revision[:12]}"

    def is_fetched(self, models: Path) -> bool:
        """Tell whether all files are there. The folder appears only when they are complete."""
        return all((self.folder(models) / name).is_file() for name in self.files)


# The int8 export of the original weights that also runs well on processors without VNNI.
_E5_REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
E5_SMALL = LocalModel(
    name=DEFAULT_MODEL,
    revision=_E5_REVISION,
    url=f"https://huggingface.co/Xenova/multilingual-e5-small/resolve/{_E5_REVISION}/",
    files={
        "config.json": "cb99455288675345e1a4f411438d5d0adbba5fbd3a67ea4fb03c015433b996c1",
        "special_tokens_map.json": "d05497f1da52c5e09554c0cd874037a083e1dc1b9cfd48034d1c717f1afc07a7",
        "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
        "tokenizer_config.json": "a1d6bc8734a6f635dc158508bef000f8e2e5a759c7d92f984b2c86e5ff53425b",
        "onnx/model_quantized.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    },
    weights="onnx/model_quantized.onnx",
    dim=384, max_tokens=512, query_prefix="query: ", document_prefix="passage: ")


def choose_model(models: Mapping[str, LocalModel], name: str | None) -> LocalModel:
    """Return the configured model."""
    chosen = name or DEFAULT_MODEL
    if chosen not in models:
        raise KernelError("unknown_model", f"FlowKit knows no local search model {chosen!r}.", model=chosen,
                          known=sorted(models))
    return models[chosen]


def fetch(model: LocalModel, models: Path) -> bool:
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
