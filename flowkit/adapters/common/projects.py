"""Find the project a session belongs to."""

from __future__ import annotations

from pathlib import Path

from flowkit.kernel import api

from .agent import Dispatch, Services


def find_root(folder: Path | None) -> Path | None:
    """Return the nearest project at or above a folder; an unusable place has none."""
    if folder is None:
        return None
    try:
        return api.discover(folder)
    except api.KernelError:
        return None


def session_root(services: Services, key: str, folder: Path | None) -> Path | None:
    """Return the project a session is bound to, else the one its folder lies in.

    The binding wins: a session never gets texts of a second project, wherever it goes.
    """
    binding = services.bindings.find(key)
    return binding.root if binding else find_root(folder)


def is_approved(dispatch: Dispatch, root: Path) -> bool:
    """Tell whether a person approved the project. A project that cannot be loaded may be approved."""
    result = dispatch("status", {}, root=root)
    if result["ok"]:
        return result["approved"] is True
    return result["error"]["code"] not in ("project_not_found", "invalid_path")


def approval_request(root: Path) -> str:
    """The only thing an agent is told about a project that nobody approved."""
    return (f"This folder is a FlowKit project that has not been approved on this machine. Ask the person to review "
            f"it and to run `flowkit allow` in {root} from their own terminal.")
