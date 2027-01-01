"""Look at the notes an agent edits: warn before the edit, register it afterwards."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

from .agent import Agent, Services
from .edits import Edit
from .notes import failure_text, outside_text, registration_text
from .projects import find_root, session_root


def warn_before_edits(services: Services, key: str, folder: Path, edits: Sequence[Edit]) -> str:
    """Name the notes that somebody else has changed since they were registered.

    The text is empty when there are none, and for notes the agent was already told about.
    """
    root = session_root(services, key, folder)
    if root is None:
        return ""
    agent = Agent(services.dispatch, key, root)
    texts = []
    for path in dict.fromkeys(edit.moved_from or edit.path for edit in edits):
        if path.is_file() and find_root(path.parent) == root:
            found = agent.run("note-status", {"path": str(path), "before_edit": True})
            if found["ok"] and "outside" in found and found["outside"]["first"]:
                texts.append(outside_text(found))
    return "\n\n".join(texts)


def register_edits(services: Services, key: str, folder: Path, edits: Sequence[Edit]) -> str:
    """Register edited notes. The text is empty when there is nothing to tell the agent."""
    root = session_root(services, key, folder)
    if root is None:
        return ""
    agent = Agent(services.dispatch, key, root)
    texts = [_register(agent, edit) for edit in edits
             if edit.path.is_file() and find_root(edit.path.parent) == root]
    return "\n\n".join(text for text in texts if text)


def _register(agent: Agent, edit: Edit) -> str:
    """Register one file if the kernel takes it for a note, so that other files stay out of the map."""
    found = agent.run("note-status", {"path": str(edit.path)})
    former = agent.run("note-status", {"path": str(edit.moved_from)}) if edit.moved_from is not None else None
    moved = former is not None and former["ok"] and "id" in former
    if not found["ok"]:
        # What stops the whole project was told at the start of the session.
        broken_map = found["error"]["code"] == "invalid_map"
        return failure_text(edit.path.name, found["error"]) if broken_map else ""
    if found["instance"] is None or not (found["candidate"] or moved):
        return ""
    address, path = found["instance"], found["path"]
    args: dict[str, Any] = {"instance": address, "paths": [path]}
    if moved and "id" not in found:
        same = former["instance"] == address
        args["moved_from"] = former["path"] if same else f"{former['instance']}:{former['id']}"
    # A change rule can run an operation here for up to 300 seconds. The plugins
    # allow 330 seconds for the post-edit hook to leave time for registration itself.
    result = agent.run("register", args)
    return registration_text(result) if result["ok"] else failure_text(f"{path} in `{address}`", result["error"])
