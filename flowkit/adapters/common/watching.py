"""Which files a host should watch and what to tell an agent when one of them changes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .agent import Agent, Services
from .projects import is_approved, session_root

# Editors often save in several steps, and a hook that registers the agent's own edit needs a moment.
_SETTLE_SECONDS = 1.5


def watched_agent(services: Services, key: str, folder: Path) -> Agent | None:
    """Return the agent of a session in an approved project."""
    root = session_root(services, key, folder)
    return Agent(services.dispatch, key, root) if root and is_approved(services.dispatch, root) else None


def watch_paths(agent: Agent, changed: Path | None = None) -> list[str] | None:
    """List the files to watch: those with a change rule and those that declare such rules.

    ``None`` when they are unknown, or when the list cannot be another one because of ``changed``.
    """
    result = agent.run("watchlist", {"all": True})
    if not result["ok"] or (changed is not None and str(changed) not in result["declared_in"]):
        return None
    return sorted({*(item["path"] for item in result["paths"]), *result["declared_in"]})


def change_result(services: Services, agent: Agent, path: Path) -> dict[str, Any]:
    """Report a saved file to the kernel once the editor has finished with it."""
    services.pause(_SETTLE_SECONDS)
    return agent.run("changed", {"path": str(path)})
