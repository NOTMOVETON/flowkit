"""Links written in the text of Markdown notes."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterator, Literal
from urllib.parse import unquote

MARKDOWN = (".md", ".markdown")
_FENCE = re.compile(r" {0,3}(?:> ?)*(?:[-*+] +|\d+[.)] +)?\s*(`{3,}|~{3,})(.*)")
_CODE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
_INLINE = re.compile(
    r"\]\(\s*(?:<(?P<quoted>[^<>\n]*)>|(?P<plain>(?:\\.|[^\s()<>\\]|\((?:\\.|[^\s()\\])*\))+))"
    r"""(?:\s+(?:"[^"]*"|'[^']*'|\([^()]*\)))?\s*\)""")
_WIKI = re.compile(r"\[\[([^\[\]\n]+)\]\]")
_SCHEME = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*:")
_ESCAPED = re.compile(r"\\([!-/:-@\[-`{-~])")


@dataclass(frozen=True)
class ProseLink:
    """One link. A ``path`` is relative to the note; a ``name`` comes from ``[[name]]``."""

    kind: Literal["path", "name"]
    target: str
    line: int

    @property
    def written(self) -> str:
        """Return the link in a form that can be found in the text."""
        return f"[[{self.target}]]" if self.kind == "name" else self.target


def _visible_lines(text: str) -> Iterator[tuple[int, str]]:
    """Yield lines outside fenced code blocks, without code spans."""
    fence = ""
    for number, line in enumerate(text.splitlines(), 1):
        match = _FENCE.match(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = ""
            continue
        if match and not (match[1][0] == "`" and "`" in match[2]):
            fence = match[1]
            continue
        yield number, _CODE.sub("", line)


def extract(text: str) -> list[ProseLink]:
    """Find relative Markdown links and ``[[wikilinks]]``; URLs, anchors and root paths are left out."""
    links = []
    for number, line in _visible_lines(text):
        for match in _INLINE.finditer(line):
            written = match["quoted"] if match["quoted"] is not None else match["plain"]
            path = unquote(_ESCAPED.sub(r"\1", written).partition("#")[0]).strip()
            if path and not path.startswith("/") and "\0" not in path and not _SCHEME.match(written):
                links.append(ProseLink("path", path, number))
        for match in _WIKI.finditer(line):
            name = match[1].partition("|")[0].rstrip("\\").partition("#")[0].strip().strip("/")
            if name:
                links.append(ProseLink("name", name, number))
    return links
