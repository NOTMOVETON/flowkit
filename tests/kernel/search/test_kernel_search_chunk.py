import pytest

from flowkit.kernel.search.api import Document, Key
from flowkit.kernel.search.chunk import HeadingChunker, clip, estimate_tokens

LONG = "Слово о деле и о других делах. " * 12


def split(text, path="n.md", about=None, **limits):
    chunker = HeadingChunker(**limits)
    return chunker.split(Document(Key("notes", "a", "n"), path, "note", ".", "Title", text, "1", about=about))


def test_sections_become_chunks_with_their_headings():
    chunks = split(f"# Title\n\n{LONG}\n## One\n{LONG}\n### Deep ##\n{LONG}\n## Two\n{LONG}")
    assert [chunk.heading for chunk in chunks] == ["Title", "Title > One", "Title > One > Deep", "Title > Two"]
    assert [chunk.context for chunk in chunks] == [chunk.heading for chunk in chunks]
    assert all(chunk.text == LONG.strip() for chunk in chunks)
    assert chunks[1].content == f"Title > One\n\n{LONG.strip()}"


def test_the_context_names_the_title_and_what_the_note_is_about():
    chunks = split(f"## One\n{LONG}\n## Two\n{LONG}", about="In short")
    assert [chunk.context for chunk in chunks] == ["Title > One\nIn short", "Title > Two"]
    assert [chunk.about for chunk in chunks] == ["", "In short"]
    assert [chunk.content for chunk in chunks] == [f"Title > {part}\nIn short\n\n{LONG.strip()}"
                                                   for part in ("One", "Two")]


def test_tiny_sections_are_joined():
    chunks = split("# Title\n## A\nshort a\n## B\nshort b\n## C\n" + LONG)
    assert len(chunks) == 1
    assert chunks[0].heading == "Title" and chunks[0].text.startswith("## A\nshort a\n## B")
    # A joined chunk never exceeds the limit.
    assert len(split("# Title\n## A\nshort a\n## C\n" + LONG, max_tokens=90)) >= 2


def test_long_sections_are_split_at_paragraphs_with_an_overlap():
    paragraphs = [f"Абзац {number}. " + "Текст про разное дело. " * 8 for number in range(12)]
    text = "\n\n".join(paragraphs)
    chunks = split(text)
    assert len(chunks) > 1
    assert all(estimate_tokens(chunk.text) <= 400 for chunk in chunks)
    assert all(chunk.text in text for chunk in chunks)
    assert all(any(f"Абзац {number}." in chunk.text for chunk in chunks) for number in range(12))
    tail = chunks[1].text.partition("\n\n")[0].rstrip()
    assert tail and chunks[0].text.endswith(tail) and estimate_tokens(tail) <= 40


def test_code_blocks_stay_whole_unless_oversized():
    code = "```python\n" + "\n\n".join(f"value_{number} = {number}  # not a heading" for number in range(15)) + "\n```"
    chunks = split(f"{LONG * 3}\n\n{code}\n\n{LONG * 2}\n\n# not first\n")
    assert sum(code in chunk.text for chunk in chunks) == 1
    big = "```\n# comment\n" + "\n".join(f"line {number} of code" for number in range(400)) + "\n```"
    pieces = split(big)
    assert len(pieces) > 1 and all(estimate_tokens(piece.text) <= 400 for piece in pieces)
    assert {piece.heading for piece in pieces} == {""}
    assert "\n".join(piece.text for piece in pieces) == big


@pytest.mark.parametrize("text", ["x" * 5000, "слово " * 3000, "漢字" * 900])
def test_text_without_structure_is_split_anyway(text):
    chunks = split(text, path="data.txt")
    assert len(chunks) > 1 and all(estimate_tokens(chunk.text) <= 400 for chunk in chunks)


def test_other_files_have_no_headings():
    assert split("# a comment\nvalue: 1\n", path="n.yaml")[0].heading == ""


@pytest.mark.parametrize("text", ["", "\n \n"])
def test_an_empty_note_is_found_by_its_title(text):
    assert [(chunk.context, chunk.text) for chunk in split(text)] == [("Title", "")]


def test_clip():
    assert clip("one two three", 2) == "one two" and clip("one two", 5) == "one two"
