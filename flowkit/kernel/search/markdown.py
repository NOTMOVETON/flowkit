"""The outline of a Markdown text: headings, fenced code and blank lines."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterator, Literal

SUFFIXES = (".md", ".markdown")
_HEADING = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
_FENCE = re.compile(r"\s*(?:> ?)*(?:[-*+] +|\d+[.)] +)?\s*(`{3,}|~{3,})(.*)")


@dataclass(frozen=True)
class Line:
    """One line with its place in the text. ``level`` and ``title`` are set for headings."""

    start: int
    end: int
    kind: Literal["heading", "code", "blank", "text"]
    level: int = 0
    title: str = ""


def lines(text: str, *, markdown: bool = True) -> Iterator[Line]:
    """Go through the lines of a text. Without ``markdown`` there are only text and blank lines."""
    fence, start = "", 0
    for raw in text.splitlines(keepends=True):
        end, line = start + len(raw), raw.rstrip("\r\n")
        marker = _FENCE.match(line) if markdown else None
        heading = _HEADING.match(line) if markdown and not fence else None
        if fence:
            yield Line(start, end, "code")
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
        elif marker and not (marker[1][0] == "`" and "`" in marker[2]):
            fence = marker[1]
            yield Line(start, end, "code")
        elif heading:
            yield Line(start, end, "heading", len(heading[1]), (heading[2] or "").strip())
        else:
            yield Line(start, end, "text" if line.strip() else "blank")
        start = end


def first_heading(text: str) -> str | None:
    """Return the first top-level heading, which serves as the title."""
    return next((line.title for line in lines(text) if line.level == 1 and line.title), None)
