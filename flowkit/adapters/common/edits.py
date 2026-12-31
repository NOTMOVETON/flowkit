"""Learn from the input of an editing tool which files it changed."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Mapping

_ADD, _UPDATE, _MOVE, _DELETE = "*** Add File: ", "*** Update File: ", "*** Move to: ", "*** Delete File: "


@dataclass(frozen=True)
class Edit:
    """A file that was written. ``moved_from`` is its former place when the same edit moved it."""

    path: Path
    moved_from: Path | None = None


def _absolute(name: str, folder: Path) -> Path:
    """Resolve the folder of a file, not the file itself: a link is not the file it leads to."""
    path = Path(os.path.normpath(folder / name))
    try:
        return path.parent.resolve() / path.name
    except (OSError, RuntimeError):
        return path


def edits_in_patch(patch: str, folder: Path) -> list[Edit]:
    """List the files an ``apply_patch`` text wrote; relative names start at ``folder``.

    Headers start a line. Lines of file content start with a space, ``+``, ``-`` or ``@``.
    """
    found: dict[Path, Edit] = {}
    updated: Path | None = None
    for line in patch.splitlines():
        header = next((item for item in (_ADD, _UPDATE, _MOVE, _DELETE) if line.startswith(item)), None)
        if header is None or not line[len(header):].strip():
            continue
        path = _absolute(line[len(header):].strip(), folder)
        if header == _MOVE and updated is not None:
            found.pop(updated, None)
            found[path] = Edit(path, updated)
        elif header == _DELETE:
            found.pop(path, None)
        elif header != _MOVE:
            found[path] = Edit(path)
        updated = path if header == _UPDATE else None
    return list(found.values())


def edited_file(tool_input: Mapping[str, object], folder: Path) -> list[Edit]:
    """Return the file a tool that edits one file was called for."""
    for name in ("file_path", "notebook_path"):
        value = tool_input.get(name)
        if isinstance(value, str) and value and "\0" not in value:
            return [Edit(_absolute(value, folder))]
    return []
