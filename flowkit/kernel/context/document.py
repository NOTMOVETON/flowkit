"""Compose the text of one answer without changing what a session is known to have."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import re
from typing import TYPE_CHECKING, Any, Callable, Mapping, TypedDict

from ..errors import KernelError
from ..io import yaml

if TYPE_CHECKING:
    from .providers import Opened


@dataclass(frozen=True)
class TextOrigin:
    """The extension version, instance and skill associated with a delivered text."""

    extension: str
    instance: str | None = None
    skill: str | None = None


class TextDiagnostic(TypedDict):
    """The identity and SHA-256 of a fragment as given in an answer."""

    name: str
    extension: str
    instance: str | None
    skill: str | None
    digest: str


class Opening(TypedDict, total=False):
    """What a complete answer of open gives the session."""

    instance: str | None
    skill: str | None
    extension: str
    origin: str
    source_digest: str


@dataclass(frozen=True)
class Fragment:
    """One text of an answer. A ``slot`` allows the text to be skipped later.

    ``shown`` is called when the answer with the fragment is given out. ``stands_for`` is the text of the
    slot when the fragment gives the same content in another form. ``results`` are as in a section.
    ``origin`` identifies a fragment of the entry, skill, rules or brief for diagnostics.
    """

    source: str
    text: str
    slot: str = ""
    shown: Callable[[], None] | None = None
    stands_for: str = ""
    results: tuple[int, ...] = ()
    origin: TextOrigin | None = None


@dataclass(frozen=True)
class Context:
    """A complete answer. ``opened`` names the skill the answer gives, if it gives one."""

    fragments: tuple[Fragment, ...]
    opened: Opened | None = None
    entry: Opening | None = None

    @property
    def text(self) -> str:
        """The answer as one text that ends with one line break."""
        return "\n\n".join(item.text for item in self.fragments) + ("\n" if self.fragments else "")

    @property
    def delivered(self) -> dict[str, str]:
        """The remembered slots with digests of their texts."""
        return {item.slot: _digest(item.stands_for or item.text) for item in self.fragments if item.slot}

    @property
    def diagnostics(self) -> list[TextDiagnostic]:
        """Return metadata for the identifiable fragments in this answer."""
        return [
            TextDiagnostic(name=item.source, extension=item.origin.extension, instance=item.origin.instance,
                           skill=item.origin.skill, digest=_digest(item.text))
            for item in self.fragments if item.origin is not None
        ]

    @property
    def opening(self) -> Opening | None:
        """Describe the entry or skill if this answer opens one."""
        target = self.opened.skill if self.opened else None
        if target is None:
            return self.entry
        instance = target.instance or target.caller
        return Opening(instance=instance.address if instance else None, skill=target.name,
                       extension=target.owner.extension.ref)


def _digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


class Document:
    """Collect fragments; only fragments with a slot may be left out as already received."""

    def __init__(self, received: Mapping[str, str], limit_bytes: int | None = None) -> None:
        self._received = received
        self._limit = limit_bytes
        self._fragments: list[Fragment] = []
        self._slots: set[str] = set()
        self._size = 0
        self.opened: Opened | None = None
        self.entry: Opening | None = None

    def has(self, slot: str, text: str) -> bool:
        """Tell whether the session or this answer has the text of a slot already."""
        return slot in self._slots or self._received.get(slot) == _digest(text.strip("\n"))

    def add(self, source: str, text: str, *, slot: str = "", repeat: bool = False,
            shown: Callable[[], None] | None = None, stands_for: str = "", results: tuple[int, ...] = (),
            origin: TextOrigin | None = None) -> None:
        """Append a fragment. ``repeat`` gives a slot again although the session has its text.

        An answer over the limit is refused as a whole, naming the ``source`` that did not fit.
        """
        text, stands_for = text.strip("\n"), stands_for.strip("\n")
        if not text.strip():
            return
        if slot:
            if slot in self._slots or (not repeat and self.has(slot, stands_for or text)):
                return
            self._slots.add(slot)
        # Fragments are separated by an empty line and the answer ends with one line break.
        self._size += len(text.encode("utf-8")) + (2 if self._fragments else 1)
        if self._limit is not None and self._size > self._limit:
            raise KernelError("context_overflow", f"The answer exceeds {self._limit} bytes at {source}.",
                              source=source, required_bytes=self._size, limit_bytes=self._limit)
        self._fragments.append(Fragment(source, text, slot, shown, stands_for, results, origin))

    def finish(self) -> Context:
        """Return the collected answer."""
        return Context(tuple(self._fragments), self.opened, self.entry)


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
