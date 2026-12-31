"""Fit messages of a wrapper into what a host passes on to the model. The kernel fits its own answers."""

from __future__ import annotations

from dataclasses import dataclass

from flowkit.kernel import api


@dataclass(frozen=True)
class Budget:
    """How much text fits. ``unit`` is one the kernel knows: ``characters`` or ``bytes``."""

    limit: int
    unit: str = "characters"

    def holds(self, text: str) -> bool:
        """Tell whether a text fits."""
        return api.text_size(text, self.unit) <= self.limit

    def without(self, text: str) -> int:
        """Return how much is left beside a text."""
        return self.limit - api.text_size(text, self.unit)


def fit_message(text: str, budget: Budget, closing: str) -> str:
    """Do the same with a text whose last paragraph says what to do about the rest, and never drop that."""
    body, gap, last = text.rpartition("\n\n")
    return fit_lines(body, Budget(budget.without(gap + last), budget.unit), closing) + gap + last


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
