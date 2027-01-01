"""User settings in ``config.yaml`` and the search options a project may override."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping
from urllib.parse import urlsplit

from .errors import KernelError
from .io import yaml
from .io.files import read_text, write_text
from .schema import validate

_TEXT = {"type": "string", "pattern": r"\S"}
_SEMANTIC = {"enum": ["off", "local", "http"]}
# More threads finish a changed note hardly sooner and cost three times the processor time.
_THREADS = 4
_LABEL = "config"
_KEY_FIELD = "/search/http/key"
USER_SCHEMA: dict[str, Any] = {
    "type": "object", "additionalProperties": False, "properties": {
        "search": {"type": "object", "additionalProperties": False, "properties": {
            "semantic": _SEMANTIC,
            "model": _TEXT,
            "http": {"type": "object", "additionalProperties": False, "properties": {
                "url": _TEXT, "model": _TEXT, "key_env": _TEXT, "key_secret": _TEXT, "key": _TEXT}},
            "external": {"type": "boolean"},
            "threads": {"type": "integer", "minimum": 1, "maximum": 256},
        }},
    },
}
# A project can narrow the choice or forbid a remote service. It can neither enable one nor
# choose where note texts and the user's key are sent, nor how much of this machine is used.
PROJECT_SEARCH_SCHEMA: dict[str, Any] = {
    "type": "object", "additionalProperties": False, "properties": {
        "semantic": _SEMANTIC, "model": _TEXT, "external": {"const": False}},
}


@dataclass(frozen=True)
class SearchConfig:
    """How to search one project. ``http`` and ``threads`` always come from the user, never from the project.

    ``decided_by_project`` names the settings that ``flowkit.yaml`` decides, so that the user cannot change them here.
    """

    semantic: str = "local"
    model: str | None = None
    http: Mapping[str, Any] = field(default_factory=dict)
    external: bool = False
    threads: int = _THREADS
    decided_by_project: frozenset[str] = frozenset()


def merge_search(user: Mapping[str, Any], project: Mapping[str, Any]) -> SearchConfig:
    """Combine the ``search`` settings of the user and of a project.

    The project may choose the kind of semantic search and the local model. It can forbid a remote
    service but never allow one.
    """
    decided = {key: project[key] for key in ("semantic", "model") if key in project}
    if project.get("external") is False:
        decided["external"] = False
    chosen = {**user, **decided}
    return SearchConfig(chosen.get("semantic", "local"), chosen.get("model"), user.get("http", {}),
                        chosen.get("external") is True, user.get("threads", _THREADS), frozenset(decided))


def is_service_address(url: str) -> bool:
    """Tell whether a text has the form of an address that search can send texts to.

    A name or password in it is refused: such an address cannot be asked, and it is shown in answers.
    """
    try:
        parts = urlsplit(url)
        return (parts.scheme in ("http", "https") and bool(parts.hostname) and "@" not in parts.netloc
                and parts.port != 0 and url.split() == [url] and (parts.path + parts.query).isascii())
    except ValueError:  # Brackets without an IPv6 address, or a port that is no number.
        return False


def _reason(exc: KernelError, pointer: str) -> str:
    """Say what is wrong with the file without repeating a text that may be the key of the service."""
    mark = getattr(exc.__cause__, "problem_mark", None)
    if mark is not None:
        return f"Invalid YAML at line {mark.line + 1}"
    misfit = exc.details.get("constraint") not in (None, "additionalProperties") and _KEY_FIELD.startswith(pointer)
    if misfit or pointer == _KEY_FIELD:
        return "The value is of the wrong kind"
    if exc.code == "invalid_path":
        return "It has to be a file of its own, not a link or a folder"
    return exc.message.removeprefix(f"{_LABEL}{pointer}: ").removesuffix(".")


class UserConfig:
    """The settings file of one user."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _text(self) -> str:
        try:
            return read_text(self.path.parent, self.path.name)
        except KernelError as exc:
            if exc.code == "missing_file":
                return "{}\n"
            raise

    def load(self) -> dict[str, Any]:
        """Read and validate all settings; a missing file means no settings."""
        try:
            return self._parse(self._text())
        except KernelError as exc:
            raise self._unusable(exc) from exc

    def _unusable(self, exc: KernelError) -> KernelError:
        """Name the file and the field: whoever reads the error may have asked for something else than settings."""
        details = {name: value for name, value in exc.details.items() if name not in ("label", "source")}
        pointer = details.get("pointer") or ""
        reason = _reason(exc, pointer)
        field_name = f"{pointer[1:].replace('/', '.')}: " if pointer else ""
        return KernelError(exc.code, f"{self.path} cannot be used. {field_name}{reason}. A person has to correct this "
                           "file in an editor; flowkit config can change it only after that.",
                           source=str(self.path), **details)

    def _parse(self, text: str) -> dict[str, Any]:
        data = yaml.load(text, source=str(self.path))
        validate(USER_SCHEMA, data, label=_LABEL)
        return data

    def get(self, key: str) -> Any:
        """Return the value at a dotted key, or ``None``."""
        node: Any = self.load()
        for part in key.split("."):
            node = node.get(part) if isinstance(node, dict) else None
        return node

    def changed(self, key: str, value: Any) -> dict[str, Any]:
        """Return all settings as they would be with another value at a dotted key."""
        return self._parse(self._edited(key, value))

    def set(self, key: str, value: Any) -> None:
        """Store a value at a dotted key; ``None`` removes it. Comments are kept."""
        edited = self._edited(key, value)
        self._parse(edited)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        write_text(self.path.parent, self.path.name, edited)

    def _edited(self, key: str, value: Any) -> str:
        *parents, last = key.split(".")

        def change(data: dict[str, Any]) -> None:
            node = data
            for part in parents:
                node = node.setdefault(part, {})
                if not isinstance(node, dict):
                    raise KernelError("invalid_value", f"{part} in {key} is not a group of settings.", key=key)
            if value is None:
                node.pop(last, None)
            else:
                node[last] = value

        text = self._text()
        # An empty flow mapping would keep its one-line style when values are added.
        return yaml.edit(text, change) if text.strip() != "{}" else self._new(change)

    @staticmethod
    def _new(change: Callable[[dict[str, Any]], None]) -> str:
        data: dict[str, Any] = {}
        change(data)
        return yaml.dump(data)
