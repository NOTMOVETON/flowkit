"""Fit texts into what a host passes on to the model, without cutting a section or a line in two."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable, Iterator


def utf8_bytes(text: str) -> int:
    """Measure a text the way a host does that estimates tokens from bytes."""
    return len(text.encode("utf-8"))


def utf16_units(text: str) -> int:
    """Measure a text the way JavaScript counts characters."""
    return len(text.encode("utf-16-le")) // 2


@dataclass(frozen=True)
class Budget:
    """How much text fits, in the unit of ``measure``."""

    limit: int
    measure: Callable[[str], int]

    def holds(self, text: str) -> bool:
        """Tell whether a text fits."""
        return self.measure(text) <= self.limit


def section_ends(attempt: Callable[[int], dict[str, Any]]) -> Iterator[int]:
    """Find the ends of the sections of an answer that is too long, in bytes.

    ``attempt`` asks for the answer with a byte limit. The kernel then refuses it, naming the size up
    to and including the first section that does not fit, so each refusal gives the next end.
    """
    limit = 1
    while True:
        result = attempt(limit)
        if result["ok"] or result["error"]["code"] != "context_overflow":
            return
        end = result["error"]["details"]["required_bytes"]
        if end <= limit:
            return
        yield end
        limit = end


def fit_sections(text: str, ends: Iterable[int], budget: Budget, closing: str) -> str:
    """Keep as many whole sections from the start as fit together with a closing text."""
    data = text.encode("utf-8")
    best = closing
    for end in ends:
        candidate = data[:end].decode("utf-8", errors="ignore").rstrip("\n") + "\n\n" + closing
        if not budget.holds(candidate):
            break
        best = candidate
    return best


def fit_lines(text: str, budget: Budget, closing: str) -> str:
    """Keep a text that fits; otherwise as many whole lines as fit together with a closing line."""
    if budget.holds(text):
        return text
    kept = ""
    for line in text.splitlines():
        if not budget.holds(f"{kept}{line}\n{closing}"):
            break
        kept += line + "\n"
    return kept + closing
