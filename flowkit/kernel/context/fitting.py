"""Fit an answer into a limited space by leaving out whole sections from its end."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Callable, Mapping, Sequence

from ..errors import KernelError
from .document import Context, Fragment, one_line

_MAX_NAMED = 12
_NAME_LENGTH = 60


def _utf16_units(text: str) -> int:
    """Count characters as JavaScript hosts do; most characters are one unit."""
    return len(text.encode("utf-16-le")) // 2


def _utf8_bytes(text: str) -> int:
    return len(text.encode("utf-8"))


UNITS: Mapping[str, Callable[[str], int]] = MappingProxyType({"characters": _utf16_units, "bytes": _utf8_bytes})


def text_size(text: str, unit: str = "characters") -> int:
    """Measure a text the way ``budget`` does."""
    return UNITS[unit](text)


@dataclass(frozen=True)
class Fitted:
    """What is given out: ``text`` is that of ``given``, and a line about ``omitted`` sections if any."""

    text: str
    given: Context
    delivered: list[str]
    omitted: list[str]


@dataclass(frozen=True)
class _Section:
    """What is given or left out as a whole. ``title`` names it to a reader."""

    name: str
    title: str
    fragments: tuple[Fragment, ...]


def _sections(context: Context) -> list[_Section]:
    """Divide an answer. The parts of a skill stay together: half of its instructions would mislead."""
    # Entry fragments come first. The first fragment without a slot starts the skill section.
    # Everything after that boundary stays together, including any fragments with slots.
    first = next((index for index, item in enumerate(context.fragments) if not item.slot), len(context.fragments))
    entries = [_Section(item.slot.lstrip(":"), _title(item), (item,)) for item in context.fragments[:first]]
    rest = context.fragments[first:]
    if not rest:
        return entries
    skill = context.opened.skill if context.opened else None
    name = skill.address if skill else rest[0].source
    return [*entries, _Section(name, name, rest)]


def _title(fragment: Fragment) -> str:
    first = fragment.text.partition("\n")[0]
    return one_line(first.lstrip("# ") if first.startswith("#") else fragment.slot.lstrip(":"), _NAME_LENGTH)


def whole(context: Context) -> Fitted:
    """Give an answer as it is."""
    return Fitted(context.text, context, [section.name for section in _sections(context)], [])


def fit(context: Context, budget: int, unit: str, repeat: str) -> Fitted:
    """Keep the sections from the start that fit together with a line about the others.

    Sections stand in the order of their importance. ``repeat`` names the call that gives the rest.
    """
    if text_size(context.text, unit) <= budget:
        return whole(context)
    sections = _sections(context)
    for count in reversed(range(len(sections))):
        kept, left = sections[:count], sections[count:]
        # A skill comes last, so it is always among the sections that are left out.
        given = Context(tuple(item for section in kept for item in section.fragments))
        text = "\n\n".join([*(item.text for item in given.fragments), _notice(left, repeat)]) + "\n"
        if text_size(text, unit) <= budget:
            return Fitted(text, given, [item.name for item in kept], [item.name for item in left])
    raise KernelError("context_overflow", f"Not even the list of what was left out fits into {budget} {unit}.",
                      budget=budget, unit=unit, required=text_size(text, unit))


def _notice(left: Sequence[_Section], repeat: str) -> str:
    named = [section.title for section in left[:_MAX_NAMED]]
    more = f" and {len(left) - _MAX_NAMED} more" if len(left) > _MAX_NAMED else ""
    return f"Left out because of the size limit: {', '.join(named)}{more}. {repeat} without a budget gives them."
