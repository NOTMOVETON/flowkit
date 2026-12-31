"""Split documents by headings into chunks of a size that a small embedding model can read."""

from __future__ import annotations

from dataclasses import dataclass
import os
import re
from typing import Iterator, Sequence

from .api import Chunk, Document
from .markdown import SUFFIXES, lines

# Wide scripts have about one token per character, other words one per six, punctuation one each.
_WIDE = "\u2e80-\U0010ffff"
_TOKENS = re.compile(rf"[{_WIDE}]|[^\W{_WIDE}]+|[^\w\s]")
_LETTERS_PER_TOKEN = 6
_LINE = re.compile(r"\n")
_SENTENCE = re.compile(r"(?<=[.!?…;])\s+")
_SPACE = re.compile(r"\s+")
_BLANK_START = re.compile(r"(?:[ \t]*\r?\n)+")
_OVERLAP_LETTERS = 200


def estimate_tokens(text: str) -> int:
    """Estimate the number of model tokens without a tokenizer."""
    return sum(1 + (len(word) - 1) // _LETTERS_PER_TOKEN for word in _TOKENS.findall(text))


def clip(text: str, max_tokens: int) -> str:
    """Cut a text to an estimated number of tokens."""
    left = max_tokens
    for match in _TOKENS.finditer(text):
        left -= 1 + (len(match[0]) - 1) // _LETTERS_PER_TOKEN
        if left < 0:
            return text[:match.start()].rstrip()
    return text


@dataclass(frozen=True)
class _Section:
    """The text below one heading up to the next one. ``start`` is at the heading, ``body`` after it."""

    headings: tuple[str, ...]
    start: int
    body: int
    end: int


@dataclass(frozen=True)
class _Block:
    """A paragraph, a fenced code block or a piece of one."""

    start: int
    end: int
    code: bool
    tokens: int


class HeadingChunker:
    """One chunk for a section; tiny sections are joined, long ones are split at paragraphs."""

    def __init__(self, max_tokens: int = 400, min_tokens: int = 60, overlap_tokens: int = 40) -> None:
        self.max_tokens = max_tokens
        self.min_tokens = min_tokens
        self.overlap_tokens = overlap_tokens
        self.id = f"headings-2/{max_tokens}/{min_tokens}/{overlap_tokens}"

    def split(self, document: Document) -> list[Chunk]:
        """Split a document; one without content gives a single chunk with its title."""
        text = document.text or ""
        markdown = document.path.lower().endswith(SUFFIXES)
        chunks: list[Chunk] = []
        for group in self._groups(text, _sections(text, markdown)):
            headings = _common(group)
            start = group[0].start if len(group) > 1 else group[0].body
            for first, last in self._pieces(text, start, group[-1].end, markdown):
                chunks.append(_chunk(document, headings, text[first:last], first_chunk=not chunks))
        return chunks or [_chunk(document, (), "", first_chunk=True)]

    def _groups(self, text: str, sections: Sequence[_Section]) -> list[list[_Section]]:
        """Join neighbours when one of them is tiny and both fit into one chunk."""
        groups: list[list[_Section]] = []
        size = 0
        for section in sections:
            own = estimate_tokens(text[section.start:section.end])
            if groups and min(size, own) < self.min_tokens and size + own <= self.max_tokens:
                groups[-1].append(section)
                size += own
            else:
                groups.append([section])
                size = own
        return groups

    def _pieces(self, text: str, start: int, end: int, markdown: bool) -> Iterator[tuple[int, int]]:
        """Pack the blocks between two positions into pieces that fit."""
        first = last = start
        size = 0
        previous: _Block | None = None
        for block in self._blocks(text, start, end, markdown):
            if previous is not None and size + block.tokens > self.max_tokens:
                yield first, last
                overlap = self._overlap(text, first, previous)
                size = estimate_tokens(text[overlap:block.start])
                first = overlap if size + block.tokens <= self.max_tokens else block.start
                size = size if first == overlap else 0
            elif previous is None:
                first = block.start
            size += block.tokens
            last, previous = block.end, block
        if previous is not None:
            yield first, last

    def _overlap(self, text: str, first: int, block: _Block) -> int:
        """Return where the next piece starts to repeat the end of the previous one. Code is not repeated."""
        if block.code:
            return block.end
        earliest = max(first + 1, block.start, block.end - _OVERLAP_LETTERS)
        for match in _SPACE.finditer(text, earliest, block.end):
            if estimate_tokens(text[match.end():block.end]) <= self.overlap_tokens:
                return match.end()
        return block.end

    def _blocks(self, text: str, start: int, end: int, markdown: bool) -> Iterator[_Block]:
        """Find paragraphs and code blocks and split those that do not fit alone."""
        opened: int | None = None
        closed, code = start, False
        for line in lines(text[start:end], markdown=markdown):
            is_code = line.kind == "code"
            if opened is not None and (line.kind == "blank" or is_code != code):
                yield from self._fit(text, opened, closed, code)
                opened = None
            if line.kind != "blank":
                if opened is None:
                    opened, code = start + line.start, is_code
                closed = start + line.end
        if opened is not None:
            yield from self._fit(text, opened, closed, code)

    def _fit(self, text: str, start: int, end: int, code: bool,
             separators: tuple[re.Pattern[str], ...] = (_LINE, _SENTENCE, _SPACE)) -> Iterator[_Block]:
        """Yield a block whole, or in pieces cut at the largest separators that make them fit."""
        end = start + len(text[start:end].rstrip())
        if start >= end:
            return
        tokens = estimate_tokens(text[start:end])
        if tokens <= self.max_tokens:
            yield _Block(start, end, code, tokens)
        elif separators:
            position = start
            for match in separators[0].finditer(text, start, end):
                yield from self._fit(text, position, match.end(), code, separators[1:])
                position = match.end()
            yield from self._fit(text, position, end, code, separators[1:])
        else:
            # One word longer than a chunk: a data blob. Cut it anywhere.
            for position in range(start, end, self.max_tokens):
                piece = text[position:min(position + self.max_tokens, end)]
                yield _Block(position, position + len(piece), code, estimate_tokens(piece))


def _sections(text: str, markdown: bool) -> list[_Section]:
    found: list[_Section] = []
    headings: list[tuple[int, str]] = []
    start = body = 0

    def close(end: int, next_level: int) -> None:
        # A heading directly above a deeper one is only named by the sections below it.
        if text[body:end].strip() or (headings and next_level <= headings[-1][0]):
            found.append(_Section(tuple(title for _, title in headings if title), start, body, end))

    for line in lines(text, markdown=markdown):
        if line.kind == "heading":
            close(line.start, line.level)
            headings = [item for item in headings if item[0] < line.level] + [(line.level, line.title)]
            start, body = line.start, line.end
    close(len(text), 0)
    return found


def _common(group: Sequence[_Section]) -> tuple[str, ...]:
    """Return the headings shared by all sections of a group."""
    return tuple(os.path.commonprefix([section.headings for section in group]))


def _chunk(document: Document, headings: tuple[str, ...], text: str, *, first_chunk: bool) -> Chunk:
    context = [document.title, *(headings[1:] if headings[:1] == (document.title,) else headings)]
    about = document.about if document.about and document.about != document.title else ""
    blank = _BLANK_START.match(text)
    body = text[blank.end() if blank else 0:].rstrip()
    path = " > ".join(context)
    if first_chunk and about:
        return Chunk(" > ".join(headings), f"{path}\n{about}", body)
    return Chunk(" > ".join(headings), path, body, about)
