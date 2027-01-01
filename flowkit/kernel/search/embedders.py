"""Ways to turn texts into vectors: a model on this machine or a remote service."""

from __future__ import annotations

from http.client import HTTPException
import json
import shlex
from types import MappingProxyType
from typing import Any, Callable, Mapping, Sequence
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from ..config import is_service_address
from ..errors import KernelError
from .api import Embedder, SearchContext
from .inference import Inference, LocalModelRunner, local_runner
from .models import LocalModel, choose_model

FETCH_COMMAND = "flowkit fetch-model"
_TIMEOUT = 60
_MAX_ANSWER = 64 * 1024 * 1024


class LocalOnnxEmbedder:
    """Runs a downloaded model on this machine."""

    def __init__(self, model: LocalModel, runner: LocalModelRunner) -> None:
        self.id = model.id
        self.dim: int | None = model.dim
        self.max_tokens = model.max_tokens
        self.pace: float | None = model.pace
        self._model = model
        self._runner = runner

    def embed_documents(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        """Embed texts to be found."""
        return [self._embed(self._model.document_prefix + text) for text in texts]

    def embed_query(self, text: str) -> Sequence[float]:
        """Embed a question."""
        return self._embed(self._model.query_prefix + text)

    def _embed(self, text: str) -> Sequence[float]:
        return self._runner.use(lambda model: _POOLING[self._model.pooling](model, text))


# One text runs alone, without padding, so its tokens all count the same.
_POOLING: Mapping[str, Callable[[Inference, str], Any]] = MappingProxyType({
    "mean": lambda model, text: model.run(text).mean(axis=0),
    "first": lambda model, text: model.run(text)[0],
    "ready": lambda model, text: model.run(text, output="sentence_embedding"),
})


class _NoRedirects(HTTPRedirectHandler):
    """A redirect would take the key and the texts to an address nobody has approved."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        """Treat every redirect as a failure."""
        return None


class HttpEmbedder:
    """Asks a service with an OpenAI-compatible ``/embeddings`` endpoint."""

    def __init__(self, url: str, model: str, key: str | None = None, *, batch: int = 64,
                 max_tokens: int = 512) -> None:
        self.id = f"http:{url}:{model}"
        self.dim: int | None = None
        self.max_tokens = max_tokens
        self.pace: float | None = None
        self._url = url
        self._name = model
        self._key = key
        self._batch = batch
        self._opener = build_opener(_NoRedirects)

    def embed_documents(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        """Embed texts to be found, several in one request."""
        return [vector for start in range(0, len(texts), self._batch)
                for vector in self._ask(list(texts[start:start + self._batch]))]

    def embed_query(self, text: str) -> Sequence[float]:
        """Embed a question."""
        return self._ask([text])[0]

    def _ask(self, texts: list[str]) -> list[Sequence[float]]:
        headers = {"Content-Type": "application/json", "User-Agent": "flowkit",
                   **({"Authorization": f"Bearer {self._key}"} if self._key else {})}
        body = json.dumps({"model": self._name, "input": texts, "encoding_format": "float"}).encode("utf-8")
        try:
            with self._opener.open(Request(self._url, body, headers), timeout=_TIMEOUT) as answer:
                data = json.loads(answer.read(_MAX_ANSWER))
            items = sorted(data["data"], key=lambda item: item["index"])
            vectors: list[Sequence[float]] = [[float(number) for number in item["embedding"]] for item in items]
        except HTTPError as exc:
            raise self._failure(f"{exc.code} {exc.reason}") from exc
        except (OSError, HTTPException) as exc:
            raise self._failure(str(exc)) from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise self._failure("the answer is not a list of embeddings") from exc
        sizes = {len(vector) for vector in vectors} | ({self.dim} if self.dim else set())
        if len(vectors) != len(texts) or len(sizes) != 1 or 0 in sizes:
            raise self._failure("the answer has another number or size of vectors than expected")
        self.dim = sizes.pop()
        return vectors

    def _failure(self, reason: str) -> KernelError:
        return KernelError("embedding_failed", f"The embedding service failed: {reason}.",
                           host=urlsplit(self._url).hostname, model=self._name)


def local_embedder(context: SearchContext) -> Embedder:
    """Build the embedder for ``search.semantic: local``."""
    model = choose_model(context.parts.models, context.config.model,
                         by_project="model" in context.config.decided_by_project)
    return LocalOnnxEmbedder(model, local_runner(context, model, FETCH_COMMAND, "embedding_failed"))


def http_embedder(context: SearchContext) -> Embedder:
    """Build the embedder for ``search.semantic: http`` if a person has allowed it."""
    config = context.config
    if "external" in config.decided_by_project:
        raise KernelError("external_not_allowed", "The project forbids sending note texts to an external service, with "
                          "search.external: false in its flowkit.yaml.")
    if not config.external:
        raise KernelError("external_not_allowed", "Note texts may not be sent to an external service: a person must "
                          "set search.external to true.",
                          enable="flowkit config search.external true")
    url, name, variable = (config.http.get(key) for key in ("url", "model", "key_env"))
    if not url or not is_service_address(url):
        raise KernelError("embedding_not_configured", "Set search.http.url in the user settings to the address of the "
                          "service, with http:// or https://.", enable="flowkit config search.http.url <address>")
    if not name:
        raise KernelError("embedding_not_configured", "Set search.http.model in the user settings to the name of a "
                          "model of the service.", enable="flowkit config search.http.model <name>")
    key, secret = context.environ.get(variable) if variable else None, config.http.get("key_secret")
    if not key and secret:
        key = context.secret(secret)
        if key is None:
            command = f"flowkit set-secret {shlex.quote(secret)} --user"
            raise KernelError("embedding_not_configured", f"The secret {secret} with the key of the embedding service "
                              f"is missing. A person can store it in a terminal with: {command}", enable=command)
        if not (key.isascii() and key.isprintable()):
            raise KernelError("embedding_not_configured", f"The secret {secret} is not a key of one line, so the "
                              "embedding service cannot get it.", secret=secret)
    if variable and not key and not config.http.get("key"):
        raise KernelError("embedding_not_configured", f"The environment variable {variable} with the key of the "
                          "embedding service is not set.", variable=variable)
    return HttpEmbedder(url, name, key or config.http.get("key"))
