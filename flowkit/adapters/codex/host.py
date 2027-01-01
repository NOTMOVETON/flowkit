"""Translate between Codex and the shared wrapper code.

Formats: https://learn.chatgpt.com/docs/hooks.md and https://developers.openai.com/plugins/build/plugins.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from ..common.agent import Services
from ..common.budget import Budget, fit_lines
from ..common.edits import Edit, edits_in_patch
from ..common.entry import Message, Seat, session_entry, worker_entry
from ..common.host import Host, Reply, context_reply, refuse_once
from ..common.payload import InvalidPayload, folder_field, text_field
from ..common.registration import register_edits, warn_before_edits
from ..common.sessions import agent_key, host_session

# Codex estimates four bytes per token. The plugin raises the limit of the entry to 4,000 tokens; every
# other text has the default of about 2,500.
_ENTRY_BUDGET = Budget(15_000, "bytes")
_BUDGET = Budget(9_000, "bytes")
_CUT = "The message was cut here."


class CodexHost(Host):
    """Codex: keys are thread ids, which MCP requests carry too; edits arrive as patches."""

    name = "codex"
    # The default ``tool_timeout_sec`` of an MCP server.
    call_seconds = 60

    def hook(self, event: str, payload: Mapping[str, Any], services: Services) -> Reply:
        """Answer an event. Codex has no event for a changed file; there the ``wait`` command helps."""
        handlers = {"SessionStart": _session_start, "SubagentStart": _subagent_start, "PreToolUse": _before_edit,
                    "PostToolUse": _after_edit}
        handler = handlers.get(event)
        return handler(payload, services) if handler else Reply()

    def call_key(self, meta: Mapping[str, Any]) -> str | None:
        """The thread that made the call; Codex sends it although its documentation does not mention it."""
        return agent_key(self.name, meta.get("threadId"))

    def process_key(self, environ: Mapping[str, str]) -> str | None:
        """Use the Codex thread of a shell command, so the hook, MCP and shell share a session."""
        return agent_key(self.name, environ.get("CODEX_THREAD_ID"))

    def process_folder(self, environ: Mapping[str, str]) -> Path | None:
        """An MCP process can start in a plugin directory. Use the thread binding or an explicit project."""
        return None


def _key(identifier: object) -> str:
    key = agent_key(CodexHost.name, identifier)
    if key is None:
        raise InvalidPayload("The event names no usable thread.")
    return key


def _seat(payload: Mapping[str, Any], thread: object, transcript: object = None) -> Seat:
    info = host_session(CodexHost.name, thread, transcript)
    return Seat(_key(thread), folder_field(payload), f"{CodexHost.name}:<agent id>", CodexHost.fills_session_key, info)


def _session_start(payload: Mapping[str, Any], services: Services) -> Reply:
    seat = _seat(payload, payload.get("session_id"), payload.get("transcript_path"))
    return context_reply("SessionStart", session_entry(services, seat, text_field(payload, "source"), _ENTRY_BUDGET))


def _subagent_start(payload: Mapping[str, Any], services: Services) -> Reply:
    """Codex gives the parent's session id and the worker's agent id and transcript path."""
    seat = _seat(payload, payload.get("agent_id"), payload.get("transcript_path"))
    return context_reply("SubagentStart", worker_entry(services, seat, _key(payload.get("session_id"))))


def _patched(payload: Mapping[str, Any]) -> tuple[str, Path, list[Edit]] | None:
    """Return the agent, its folder and the files of an ``apply_patch`` call."""
    given = payload.get("tool_input")
    patch = given.get("command") if isinstance(given, Mapping) else None
    if payload.get("tool_name") != "apply_patch" or not isinstance(patch, str):
        return None
    folder = folder_field(payload)
    return _key(payload.get("agent_id") or payload.get("session_id")), folder, edits_in_patch(patch, folder)


def _before_edit(payload: Mapping[str, Any], services: Services) -> Reply:
    found = _patched(payload)
    return refuse_once(fit_lines(warn_before_edits(services, *found), _BUDGET, _CUT)) if found else Reply()


def _after_edit(payload: Mapping[str, Any], services: Services) -> Reply:
    found = _patched(payload)
    if found is None:
        return Reply()
    return context_reply("PostToolUse", Message(fit_lines(register_edits(services, *found), _BUDGET, _CUT)))
