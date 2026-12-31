"""A third agent environment, written with nothing but what ``flowkit/adapters/hosts.py`` describes."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from flowkit.adapters.common.agent import Services
from flowkit.adapters.common.budget import Budget
from flowkit.adapters.common.entry import Seat, session_entry
from flowkit.adapters.common.host import Host, Reply, context_reply
from flowkit.adapters.common.sessions import agent_key


class PalHost(Host):
    """Pal announces a conversation as ``hello`` and puts its number into every MCP request."""

    name = "pal"
    call_seconds = 5
    tool_meta = {"open": {"pal/keep": True}}

    def hook(self, event: str, payload: Mapping[str, Any], services: Services) -> Reply:
        """Answer the one event Pal has."""
        key = agent_key(self.name, payload.get("talk"))
        if event != "hello" or key is None:
            return Reply()
        seat = Seat(key, Path(payload["folder"]), f"{self.name}:<number>")
        return context_reply(event, session_entry(services, seat, "startup", Budget(10_000, "characters")))

    def call_key(self, meta: Mapping[str, Any]) -> str | None:
        """The conversation that made the call."""
        return agent_key(self.name, meta.get("talk"))

    def process_folder(self, environ: Mapping[str, str]) -> Path | None:
        """Nothing: one server works for all conversations."""
        return None
