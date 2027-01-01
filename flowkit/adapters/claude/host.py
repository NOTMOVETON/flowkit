"""Translate between Claude Code and the shared wrapper code.

Formats: https://code.claude.com/docs/en/hooks.md and https://code.claude.com/docs/en/mcp.md.
"""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

from ..common.agent import Services
from ..common.budget import Budget, fit_lines, fit_message
from ..common.edits import edited_file
from ..common.entry import Message, Seat, session_entry, worker_entry
from ..common.host import Host, Reply, context_reply, refuse_once
from ..common.payload import InvalidPayload, folder_field, text_field
from ..common.registration import register_edits, warn_before_edits
from ..common.sessions import SESSION_ARGUMENT, agent_key, host_session
from ..common.watching import news_after, watch_paths, watched_agent

TOOL_PREFIX = "mcp__plugin_flowkit_flowkit__"
# Claude Code replaces hook texts above 10,000 characters with a short preview.
_BUDGET = Budget(9_500)
_CUT = "The message was cut here."
_LONG_RESULT = 400_000


class ClaudeHost(Host):
    """Claude Code: keys come from hook payloads, edits from file tools, wake-ups from ``FileChanged``."""

    name = "claude"
    # ``PreToolUse`` sets it, in the main agent and in subagents.
    fills_session_key = True
    # Claude Code gives up on a silent stdio call after 30 minutes.
    call_seconds = 1800
    tool_meta = MappingProxyType({
        "open": MappingProxyType({"anthropic/alwaysLoad": True, "anthropic/maxResultSizeChars": _LONG_RESULT}),
        "brief": MappingProxyType({"anthropic/maxResultSizeChars": _LONG_RESULT}),
    })

    def hook(self, event: str, payload: Mapping[str, Any], services: Services) -> Reply:
        """Answer an event. ``wake`` is the background handler of ``FileChanged``."""
        handlers = {"SessionStart": _session_start, "SubagentStart": _subagent_start, "PreToolUse": _before_tool,
                    "PostToolUse": _after_edit, "FileChanged": _refresh_watching, "wake": _wake}
        handler = handlers.get(event)
        return handler(payload, services) if handler else Reply()

    def process_key(self, environ: Mapping[str, str]) -> str | None:
        """The session that started the process. It names the main agent, also in the shell of a subagent.

        A server keeps the variable it was started with, so there it is right until ``/clear`` only.
        """
        return agent_key(self.name, environ.get("CLAUDE_CODE_SESSION_ID"))

    def process_folder(self, environ: Mapping[str, str]) -> Path | None:
        """The project folder Claude Code passes to the servers it starts."""
        return Path(environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())


def _key(payload: Mapping[str, Any]) -> str:
    """The key of the agent an event happened in: the session, or one of its subagents."""
    worker = payload.get("agent_id")
    key = agent_key(ClaudeHost.name, payload.get("session_id"), *([worker] if worker else []))
    if key is None:
        raise InvalidPayload("The event names no usable session.")
    return key


def _seat(payload: Mapping[str, Any]) -> Seat:
    worker = payload.get("agent_id")
    # SubagentStart carries the main session's transcript.
    info = host_session(ClaudeHost.name, worker or payload.get("session_id"),
                        None if worker else payload.get("transcript_path"))
    return Seat(_key(payload), folder_field(payload), fills_key=ClaudeHost.fills_session_key, session_info=info)


def _session_start(payload: Mapping[str, Any], services: Services) -> Reply:
    seat = _seat(payload)
    message = session_entry(services, seat, text_field(payload, "source"), _BUDGET)
    agent = watched_agent(services, seat.key, seat.folder)
    return context_reply("SessionStart", message, watchPaths=watch_paths(agent) if agent else None)


def _subagent_start(payload: Mapping[str, Any], services: Services) -> Reply:
    text_field(payload, "agent_id")
    parent = agent_key(ClaudeHost.name, payload.get("session_id"))
    return context_reply("SubagentStart", worker_entry(services, _seat(payload), str(parent)))


def _before_tool(payload: Mapping[str, Any], services: Services) -> Reply:
    """Put the key of the calling agent into the arguments of a FlowKit tool, and look at a file before its edit.

    No tool is ever permitted here: whether it may run stays with the person.
    """
    given = payload.get("tool_input")
    if not isinstance(given, Mapping):
        return Reply()
    if not text_field(payload, "tool_name").startswith(TOOL_PREFIX):
        folder = folder_field(payload)
        text = warn_before_edits(services, _key(payload), folder, edited_file(given, folder))
        return refuse_once(fit_lines(text, _BUDGET, _CUT))
    key = _key(payload)
    if given.get(SESSION_ARGUMENT) == key:
        return Reply()  # In auto mode a changed call has to be reviewed again, so do not touch a right one.
    return context_reply("PreToolUse", Message(), updatedInput={**given, SESSION_ARGUMENT: key})


def _after_edit(payload: Mapping[str, Any], services: Services) -> Reply:
    given = payload.get("tool_input")
    if not isinstance(given, Mapping):
        return Reply()
    folder = folder_field(payload)
    text = register_edits(services, _key(payload), folder, edited_file(given, folder))
    return context_reply("PostToolUse", Message(fit_lines(text, _BUDGET, _CUT)))


def _refresh_watching(payload: Mapping[str, Any], services: Services) -> Reply:
    """Answer in time with a new watch list when the session may be bound to something else than before."""
    path = Path(text_field(payload, "file_path"))
    agent = watched_agent(services, _key(payload), folder_field(payload))
    return context_reply("FileChanged", Message(), watchPaths=watch_paths(agent, path) if agent else None)


def _wake(payload: Mapping[str, Any], services: Services) -> Reply:
    """Wake the agent when something happened that it is bound to. The text of this handler reaches the model."""
    path = Path(text_field(payload, "file_path"))
    agent = watched_agent(services, _key(payload), folder_field(payload))
    if agent is None:
        return Reply()
    answer, finish = news_after(services, agent, path)
    result = answer.result
    if not result["ok"]:
        finish()
        raise RuntimeError(result["error"]["message"])
    if not result["text"]:
        return Reply(finish=finish)
    return Reply(wake=fit_message(result["text"], _BUDGET, _CUT), confirm=answer.confirm, finish=finish)
