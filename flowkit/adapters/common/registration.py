"""Register the notes an agent has just edited and say what deserves its attention."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from .agent import Agent, Services
from .edits import Edit
from .notes import failure_text, registration_text
from .projects import find_root, session_root


def register_edits(services: Services, key: str, folder: Path, edits: Sequence[Edit]) -> str:
    """Register edited notes. The text is empty when there is nothing to tell the agent."""
    root = session_root(services, key, folder)
    if root is None or not edits:
        return ""
    agent = Agent(services.dispatch, key, root)
    overview = agent.run("status")
    if not overview["ok"] or not overview["approved"]:
        return ""
    # A file inside a broken instance belongs to nobody until the instance is repaired.
    owners: dict[Path, str | None] = {root / item["path"]: None for item in overview["broken"]}
    owners.update({root / item["path"]: item["address"] for item in overview["instances"]})
    texts = [_register(agent, owners, edit) for edit in edits
             if edit.path.is_file() and find_root(edit.path.parent) == root]
    return "\n\n".join(text for text in texts if text)


def _register(agent: Agent, owners: Mapping[Path, str | None], edit: Edit) -> str:
    """Register one file, so that a file which is no note does not keep others out of the map."""
    owner = _innermost(edit.path, owners)
    address = owners[owner] if owner else None
    if owner is None or address is None:
        return ""
    path = edit.path.relative_to(owner).as_posix()
    args: dict[str, Any] = {"instance": address, "paths": [path]}
    if edit.moved_from is not None and _innermost(edit.moved_from, owners) == owner:
        args["moved_from"] = edit.moved_from.relative_to(owner).as_posix()
    result = agent.run("register", args)
    if result["ok"]:
        return registration_text(result)
    return "" if result["error"]["code"] == "ignored_path" else failure_text(address, path, result["error"])


def _innermost(path: Path, folders: Mapping[Path, object]) -> Path | None:
    around = [folder for folder in folders if path.is_relative_to(folder) and path != folder]
    return max(around, key=lambda folder: len(folder.parts), default=None)
