"""Every diagram of the documentation has content and begins with a type that mermaid knows."""

from __future__ import annotations

from pathlib import Path
import re

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]
TYPES = {"flowchart", "sequenceDiagram", "stateDiagram-v2", "erDiagram", "classDiagram", "timeline"}
NOTES = [REPOSITORY / "README.md", *sorted((REPOSITORY / "docs").rglob("*.md"))]

_OPENED = re.compile(r"^```mermaid", re.MULTILINE)
_DIAGRAM = re.compile(r"^```mermaid\n(?P<text>.*?)^```$", re.MULTILINE | re.DOTALL)


def _diagrams(note: Path) -> list[str]:
    text = note.read_text(encoding="utf-8")
    found = [match["text"] for match in _DIAGRAM.finditer(text)]
    assert len(found) == len(_OPENED.findall(text)), "A diagram is opened with ```mermaid and closed with ```."
    return found


@pytest.mark.parametrize("note", NOTES, ids=lambda note: note.relative_to(REPOSITORY).as_posix())
def test_diagrams_have_a_known_type_and_content(note):
    for diagram in _diagrams(note):
        first, *rest = [line for line in diagram.splitlines() if line.strip()] or [""]
        assert first.split(" ")[0] in TYPES, f"unknown type of diagram: {first!r}"
        assert rest, f"a diagram without content: {first!r}"


def test_the_overview_of_the_architecture_has_a_diagram():
    assert _diagrams(REPOSITORY / "docs" / "architecture" / "overview.md")
