"""Turn the agent commands of the kernel into MCP tools and back."""

from __future__ import annotations

import copy
from types import MappingProxyType
from typing import Any, Mapping

from flowkit.kernel import api

from ..common.host import Host
from ..common.sessions import SESSION_ARGUMENT

PROJECT_ARGUMENT = "project_root"
_PREFIX = "flowkit_"
_SPARE_SECONDS = 10
_ADDED: Mapping[str, Any] = MappingProxyType({
    PROJECT_ARGUMENT: {"type": "string", "description": "Absolute path of the FlowKit project. Needed only when the "
                       "session was not started inside it."},
    SESSION_ARGUMENT: {"type": "string", "description": "Filled in by the FlowKit plugin. Pass it only if FlowKit "
                       "gave this agent a key when it started; never make one up."},
})
# Classify new commands here by hand for hosts that ask a person before some calls.
# Use READ_ONLY for reads and ADDITIVE for non-destructive local updates. Leave commands
# that replace or remove project content, run extension code or use the network unannotated.
READ_ONLY = frozenset({
    "status", "extensions", "validate", "brief", "read", "map", "types", "links", "problems", "state", "rules",
    "assignments.get", "assignments.resume", "assignments.attachment", "search", "secrets", "programs",
    "feedback.list", "feedback.show", "feedback.report",
})
ADDITIVE = frozenset({
    "open", "reset", "ack", "check", "register", "link", "assignments.create", "assignments.complete",
    "assignments.problem", "watchlist", "follow",
    "feedback.add", "new-extension",
})


def agent_tools() -> Mapping[str, api.Command]:
    """Return the commands an agent may run by tool name. Commands for a person are never offered."""
    return MappingProxyType({_PREFIX + command.name.replace(".", "_").replace("-", "_"): command
                             for command in api.COMMANDS if command.audience == "agent"})


def longest_call(host: Host) -> int | None:
    """Return how long a call may take, in seconds, so that it answers before the host gives up."""
    return None if host.call_seconds is None else host.call_seconds - _SPARE_SECONDS


def describe_tools(host: Host) -> list[dict[str, Any]]:
    """Describe every tool for ``tools/list``."""
    return [_describe(name, command, host) for name, command in agent_tools().items()]


def _describe(name: str, command: api.Command, host: Host) -> dict[str, Any]:
    schema = copy.deepcopy(command.arguments)
    schema["properties"].update(copy.deepcopy(dict(_ADDED)))
    about, longest = command.description, longest_call(host)
    if command.name == "wait" and longest is not None:
        about += f" One call waits for at most {longest} seconds here. When the time ran out, call the tool again."
    tool: dict[str, Any] = {"name": name, "description": about, "inputSchema": schema}
    if command.name in READ_ONLY | ADDITIVE:
        tool["annotations"] = {"readOnlyHint": command.name in READ_ONLY, "destructiveHint": False,
                               "openWorldHint": False}
    if command.name in host.tool_meta:
        tool["_meta"] = dict(host.tool_meta[command.name])
    return tool
