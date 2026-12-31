"""Register the notes an agent has just edited and say what deserves its attention."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

from .agent import Agent, Services
from .edits import Edit
from .notes import failure_text, registration_text
from .projects import find_root, session_root


@dataclass(frozen=True)
class _Note:
    """An edited file inside an instance folder; paths are relative to that folder."""

    path: str
    moved_from: str | None = None


def register_edits(services: Services, key: str, folder: Path, edits: Sequence[Edit]) -> str:
    """Register edited notes. The text is empty when there is nothing to tell the agent."""
    root = session_root(services, key, folder)
    if root is None or not edits:
        return ""
    agent = Agent(services.dispatch, key, root)
    overview = agent.run("status")
    if not overview["ok"] or not overview["approved"]:
        return ""
    texts = []
    for address, notes in _by_instance(root, overview, edits).items():
        for paths, note_id in _requests(agent, address, notes):
            fixed = {"id": note_id} if note_id else {}
            result = agent.run("register", {"instance": address, "paths": paths, **fixed})
            texts.append(registration_text(result) if result["ok"] else failure_text(address, paths, result["error"]))
    return "\n\n".join(text for text in texts if text)


def _by_instance(root: Path, overview: dict[str, Any], edits: Iterable[Edit]) -> dict[str, list[_Note]]:
    """Group edits by the innermost instance around them. Files elsewhere or in a broken instance are left out."""
    owners = {root / item["path"]: item["address"] for item in overview["instances"]}
    owners.update({root / item["path"]: None for item in overview["broken"]})
    found: dict[str, list[_Note]] = {}
    for edit in edits:
        owner = _owner(edit.path, owners)
        address = owners.get(owner) if owner else None
        if owner is None or address is None or find_root(edit.path.parent) != root or not _is_file(edit.path):
            continue
        origin = edit.moved_from
        inside = origin is not None and _owner(origin, owners) == owner
        found.setdefault(address, []).append(_Note(
            edit.path.relative_to(owner).as_posix(), origin.relative_to(owner).as_posix() if inside else None))
    return found


def _owner(path: Path, folders: Iterable[Path]) -> Path | None:
    around = [folder for folder in folders if path.is_relative_to(folder) and path != folder]
    return max(around, key=lambda folder: len(folder.parts), default=None)


def _is_file(path: Path) -> bool:
    return path.is_file() and not path.is_symlink()


def _requests(agent: Agent, address: str, notes: Sequence[_Note]) -> list[tuple[list[str], str | None]]:
    """Decide what to register: all plain edits together, every moved note alone so that it keeps its id."""
    known = {note.path for note in notes if _note_id(agent, address, note.path)}
    free = _unregistered(agent, address) if len(known) < len(notes) else frozenset()
    plain: list[str] = []
    moved: list[tuple[list[str], str | None]] = []
    for note in notes:
        if note.path in known:
            plain.append(note.path)
        elif note.path in free:
            note_id = _note_id(agent, address, note.moved_from) if note.moved_from else None
            if note_id:
                moved.append(([note.path], note_id))
            else:
                plain.append(note.path)
    return ([(plain, None)] if plain else []) + moved


def _note_id(agent: Agent, address: str, path: str) -> str | None:
    """Look a registered path up; the map takes a file for the folder that holds only itself."""
    result = agent.run("map", {"instance": address, "folder": path})
    files = result["files"] if result["ok"] else []
    return next((item["id"] for item in files if item["path"] == path), None)


def _unregistered(agent: Agent, address: str) -> frozenset[str]:
    """List files that could be notes and are not. Only the kernel knows what the map ignores."""
    result = agent.run("problems", {"instance": address})
    if not result["ok"]:
        return frozenset()
    found = next(iter(result["instances"]), {})
    return frozenset([*found.get("unregistered", ()), *(item["path"] for item in found.get("moved", ()))])
