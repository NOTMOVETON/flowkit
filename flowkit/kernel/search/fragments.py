"""Choose the part of a text to show for a query."""

from __future__ import annotations

from typing import Collection

from .normalize import Normalizer

_LETTERS = 280
_BEFORE = 60


def fragment(text: str, terms: Collection[str], normalizer: Normalizer) -> str:
    """Return the piece of the original text with the most different query words, or its beginning."""
    if len(text) <= _LETTERS:
        return text
    tokens = list(normalizer.tokens(text))
    hits = [token for token in tokens if token.stem in terms]
    start = best = 0
    for index, hit in enumerate(hits):
        inside = {other.stem for other in hits[index:] if other.end <= hit.start + _LETTERS - _BEFORE}
        if len(inside) > best:
            best, start = len(inside), max(0, hit.start - _BEFORE)
    start = min(start, len(text) - _LETTERS)
    end = start + _LETTERS
    # Do not cut words, unless a single one fills the whole piece.
    first = next((token.start for token in tokens if start <= token.start < end), start) if start else 0
    last = max((token.end for token in tokens if first < token.end <= end), default=end) if end < len(text) else end
    return f"{'…' if first else ''}{text[first:last].strip()}{'…' if last < len(text) else ''}"
