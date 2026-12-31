"""Compose the text of one answer without changing what a session is known to have."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import re
from typing import TYPE_CHECKING, Any, Mapping

from ..errors import KernelError
from ..io import yaml

if TYPE_CHECKING:
    from .providers import Opened


@dataclass(frozen=True)
class Context:
    """A complete answer.

    ``delivered`` maps remembered slots to digests of their texts. ``opened`` names the skill the
    answer gives, if it gives one.
    """

    text: str
    delivered: dict[str, str]
    opened: Opened | None = None


class Document:
    """Collect fragments; only fragments with a slot may be left out as already received."""

    def __init__(self, received: Mapping[str, str], limit_bytes: int | None = None) -> None:
        self._received = received
        self._limit = limit_bytes
        self._delivered: dict[str, str] = {}
        self._chunks: list[str] = []
        self._size = 0
        self.opened: Opened | None = None

    def add(self, source: str, text: str, *, slot: str = "", repeat: bool = False) -> None:
        """Append a fragment. ``repeat`` gives a slot again although the session has its text.

        An answer over the limit is refused as a whole, naming the ``source`` that did not fit.
        """
        text = text.strip("\n")
        if not text.strip():
            return
        if slot:
            digest = sha256(text.encode("utf-8")).hexdigest()
            if slot in self._delivered or (not repeat and self._received.get(slot) == digest):
                return
            self._delivered[slot] = digest
        # Fragments are separated by an empty line and the answer ends with one line break.
        self._size += len(text.encode("utf-8")) + (2 if self._chunks else 1)
        if self._limit is not None and self._size > self._limit:
            raise KernelError("context_overflow", f"The answer exceeds {self._limit} bytes at {source}.",
                              source=source, required_bytes=self._size, limit_bytes=self._limit)
        self._chunks.append(text)

    def finish(self) -> Context:
        """Return the collected answer."""
        return Context("\n\n".join(self._chunks) + ("\n" if self._chunks else ""), self._delivered, self.opened)


def fenced(text: str, language: str) -> str:
    """Put a text into a code block that no line inside the text can close."""
    longest = max((len(ticks) for ticks in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}{language}\n{text}" + ("" if text.endswith("\n") else "\n") + fence


def fenced_yaml(text: str) -> str:
    """Show YAML as it was written."""
    return fenced(text, "yaml")


def fenced_value(value: Any) -> str:
    """Show a value as a YAML code block."""
    return fenced_yaml(yaml.dump(value))


def one_line(text: str, limit: int = 200) -> str:
    """Shorten a description for a list; the full text is given where the item is opened."""
    line = " ".join(text.split())
    return line if len(line) <= limit else line[:limit - 1].rstrip() + "…"
