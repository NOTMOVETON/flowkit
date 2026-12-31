"""Take the text of secrets out of what the code of an extension answers."""

from __future__ import annotations

import json
from typing import Any, Iterable, Iterator

MASK = "[secret]"
_FIRST_LOOK = 16


def _forms(value: str) -> Iterator[str]:
    """Give a text as it is and as it looks inside JSON and in a Python traceback."""
    yield value
    yield json.dumps(value)[1:-1]
    yield json.dumps(value, ensure_ascii=False)[1:-1]
    yield repr(value)[1:-1]


class Mask:
    """Replaces every occurrence of some texts with a mark. Without texts it changes nothing.

    It knows only the complete text, plain or escaped: a part of it, or another encoding, gets through.
    """

    def __init__(self, values: Iterable[str] = ()) -> None:
        forms = {form for value in values if value for form in _forms(value)}
        # The longest first, so that a secret inside another one does not spoil it.
        self._forms = sorted(forms, key=lambda form: (-len(form), form))

    def text(self, text: str, *, complete: bool = True) -> str:
        """Mask a text. One that is not ``complete`` may also end in the middle of a secret."""
        for form in self._forms:
            text = text.replace(form, MASK)
        if complete:
            return text
        cut = min((self._begun(text, form) for form in self._forms), default=len(text))
        return text if cut == len(text) else text[:cut] + MASK

    @staticmethod
    def _begun(text: str, form: str) -> int:
        """Return where the beginning of a secret starts that reaches to the end of the text, else its length."""
        start = text.find(form[0], max(0, len(text) - len(form) + 1))
        while start != -1:
            if form.startswith(text[start:start + _FIRST_LOOK]) and form.startswith(text[start:]):
                return start
            start = text.find(form[0], start + 1)
        return len(text)

    def value(self, value: Any, known: frozenset[str] = frozenset()) -> Any:
        """Mask all texts, names of fields and numbers in JSON data, except those that are ``known`` already."""
        if not self._forms:
            return value
        if isinstance(value, str):
            return value if value in known else self.text(value)
        if isinstance(value, dict):
            return {self.value(key, known): self.value(item, known) for key, item in value.items()}
        if isinstance(value, list):
            return [self.value(item, known) for item in value]
        if isinstance(value, bool) or value is None or str(value) in known:
            return value
        return MASK if str(value) in self._forms else value


def texts_in(value: Any) -> frozenset[str]:
    """Return all texts, names of fields and numbers in JSON data, as texts."""
    if isinstance(value, str):
        return frozenset((value,))
    if isinstance(value, dict):
        return frozenset(value).union(*map(texts_in, value.values()))
    if isinstance(value, list):
        return frozenset().union(*map(texts_in, value))
    return frozenset((str(value),))
