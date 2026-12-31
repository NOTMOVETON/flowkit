"""User settings in ``config.yaml`` and the search options a project may override."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping

from .errors import KernelError
from .io import yaml
from .io.files import read_text, write_text
from .schema import validate

_TEXT = {"type": "string", "pattern": r"\S"}
_SEMANTIC = {"enum": ["off", "local", "http"]}
# More threads finish a changed note hardly sooner and cost three times the processor time.
_THREADS = 4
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
    """How to search one project. ``http`` and ``threads`` always come from the user, never from the project."""

    semantic: str = "local"
    model: str | None = None
    http: Mapping[str, Any] = field(default_factory=dict)
    external: bool = False
    threads: int = _THREADS


def merge_search(user: Mapping[str, Any], project: Mapping[str, Any]) -> SearchConfig:
    """Combine the ``search`` settings of the user and of a project.

    The project may choose the kind of semantic search and the local model. It can forbid a remote
    service but never allow one.
    """
    chosen = {**user, **{key: project[key] for key in ("semantic", "model") if key in project}}
    allowed = user.get("external") is True and project.get("external") is not False
    return SearchConfig(chosen.get("semantic", "local"), chosen.get("model"), user.get("http", {}), allowed,
                        user.get("threads", _THREADS))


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
        return self._parse(self._text())

    def _parse(self, text: str) -> dict[str, Any]:
        data = yaml.load(text, source=str(self.path))
        validate(USER_SCHEMA, data, label="config")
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
