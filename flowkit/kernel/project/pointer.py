"""The line in the rules files of a repository that leads agents without a plugin to FlowKit."""

from __future__ import annotations

import os
from pathlib import Path

from ..errors import KernelError
from ..io.files import read_text, write_text

AGENTS, CLAUDE = "AGENTS.md", "CLAUDE.md"
LINE = ("This project is managed with FlowKit: begin a session with `flowkit open` and work by what it prints. "
        "`flowkit help` lists the commands.")


def _names_flowkit(root: Path, file: str) -> bool | None:
    """Tell whether a rules file names FlowKit; ``None`` when it is missing or cannot be read here."""
    try:
        return "flowkit" in read_text(root, file).lower()
    except KernelError:
        return None


def files_without_pointer(root: Path) -> list[str]:
    """Return the rules files that should lead to FlowKit but do not.

    ``AGENTS.md`` counts even when it is missing, ``CLAUDE.md`` only when the project has one of its
    own that does not include ``AGENTS.md``.
    """
    lacking = [] if _names_flowkit(root, AGENTS) or os.path.islink(root / AGENTS) else [AGENTS]
    if _names_flowkit(root, CLAUDE) is False and f"@{AGENTS}" not in read_text(root, CLAUDE):
        lacking.append(CLAUDE)
    return lacking


def is_named(root: Path) -> bool:
    """Tell whether at least one rules file names FlowKit."""
    return any(_names_flowkit(root, file) for file in (AGENTS, CLAUDE))


def written_by_us(root: Path) -> list[str]:
    """Return the rules files that hold nothing but our line."""
    found = []
    for file in (AGENTS, CLAUDE):
        try:
            found += [file] if read_text(root, file).strip() == LINE else []
        except KernelError:
            continue
    return found


def add_pointer(root: Path) -> list[str]:
    """Append the line to the rules files that lack it and return their names."""
    changed = files_without_pointer(root)
    for file in changed:
        text = read_text(root, file) if os.path.lexists(root / file) else ""
        gap = "" if not text else "\n" if text.endswith("\n") else "\n\n"
        write_text(root, file, f"{text}{gap}{LINE}\n")
    return changed
