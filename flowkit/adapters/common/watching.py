"""Which files a host should watch and what to tell an agent when one of them changes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .agent import Agent, Services
from .projects import is_approved, session_root

_PROJECT_FILE, _MAP_FILE = "flowkit.yaml", "map.yaml"
# Editors often save in several steps, and a hook that registers the agent's own edit needs a moment.
_SETTLE_SECONDS = 1.5


def is_declaration(path: Path) -> bool:
    """Tell whether a change of this file can change what has to be watched."""
    return path.name in (_PROJECT_FILE, _MAP_FILE)


def watched_agent(services: Services, key: str, folder: Path) -> Agent | None:
    """Return the agent of a session in an approved project."""
    root = session_root(services, key, folder)
    return Agent(services.dispatch, key, root) if root and is_approved(services.dispatch, root) else None


def _watched(agent: Agent) -> list[str] | None:
    result = agent.run("watchlist")
    return [item["path"] for item in result["paths"]] if result["ok"] else None


def watch_paths(agent: Agent) -> list[str] | None:
    """List the files with a change rule and the files that declare such rules; ``None`` if unknown."""
    watched, overview = _watched(agent), agent.run("status")
    if watched is None or not overview["ok"] or agent.root is None:
        return None
    maps = [agent.root / item["path"] / _MAP_FILE for item in overview["instances"]]
    return sorted({*watched, str(agent.root / _PROJECT_FILE), *map(str, maps)})


def change_result(services: Services, agent: Agent, path: Path) -> dict[str, Any] | None:
    """Report a saved file to the kernel; ``None`` when the file has no change rule."""
    if str(path) not in (_watched(agent) or ()):
        return None
    services.pause(_SETTLE_SECONDS)
    return agent.run("changed", {"path": str(path)})
