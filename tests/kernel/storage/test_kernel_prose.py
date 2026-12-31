import pytest

from flowkit.kernel.storage.prose import extract


def targets(text):
    return [(link.kind, link.target, link.line) for link in extract(text)]


def test_both_link_styles():
    assert targets("See [a](x.md) and\n![pic](img/p.png 'Title') [[Name]] [[b|text]] [[c#Part|t]] [[d/e.md]]") == [
        ("path", "x.md", 1), ("path", "img/p.png", 2), ("name", "Name", 2), ("name", "b", 2), ("name", "c", 2),
        ("name", "d/e.md", 2)]


@pytest.mark.parametrize("written, expected", [
    ("../d/x.md#part", "../d/x.md"), ("<my note.md>", "my note.md"), ("my%20note.md", "my note.md"),
    ("%D0%B0.md", "а.md"), ("обзор.md", "обзор.md"), ("a_(b).md", "a_(b).md"), (r"a\(b.md", "a(b.md"),
    ("что?.md", "что?.md"),
])
def test_written_paths(written, expected):
    assert targets(f"[x]({written})") == [("path", expected, 1)]


@pytest.mark.parametrize("text", [
    "[x](https://a.b/c.md)", "[x](mailto:a@b.c)", "[x](//host/x.md)", "[x](/root.md)", "[x](#part)", "[x]()",
    "[[#Part]]", "[[ ]]", "`[x](y.md)` and ``[[z]]``",
    "```\n[x](y.md)\n```", "~~~~ md\n[x](y.md)\n~~~\n[[z]]\n~~~~", "- item\n  ```\n  [x](y.md)\n  ```",
    "```\n[[never closed]]",
])
def test_ignored_links(text):
    assert targets(text) == []


def test_text_after_a_code_block_counts():
    assert targets("```\n[[a]]\n```\n[[b]]\n```inline``` [[c]]") == [("name", "b", 4), ("name", "c", 5)]
    assert targets(r"| [[a\|text]] |") == [("name", "a", 1)]
