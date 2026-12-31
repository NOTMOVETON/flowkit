"""Which files a host should watch for a session and what to tell its agent when one of them changes."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from .agent import Agent, Answer, Services
from .projects import is_approved, session_root

# Editors often save in several steps, and a hook that registers the agent's own edit needs a moment.
_SETTLE_SECONDS = 1.5


def watched_agent(services: Services, key: str, folder: Path) -> Agent | None:
    """Return the agent of a session in an approved project."""
    root = session_root(services, key, folder)
    return Agent(services.dispatch, key, root) if root and is_approved(services.dispatch, root) else None


def watch_paths(agent: Agent, changed: Path | None = None) -> list[str] | None:
    """List the files to watch: those that tell of what the session is bound to, and those that declare it.

    One of the latter is there for every session, so that the list grows once the session is bound to something.
    ``None`` when they are unknown, or when the list cannot be another one because of ``changed``.
    """
    result = agent.run("watchlist", {"all": True})
    if not result["ok"] or (changed is not None and str(changed) not in result["declared_in"]):
        return None
    return sorted({*(item["path"] for item in result["paths"]), *result["declared_in"]})


def news_after(services: Services, agent: Agent, path: Path) -> tuple[Answer, Callable[[], None]]:
    """Report a saved file to the kernel once the editor has finished with it, and get what the session has to hear.

    The second value ends the turn of this process; call it once the answer is confirmed.
    """
    services.pause(_SETTLE_SECONDS)
    finish = services.bindings.turn(str(agent.key))
    try:
        return agent.answer("changed", {"path": str(path)}), finish
    except BaseException:
        finish()
        raise
