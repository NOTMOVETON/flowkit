"""What a wrapper of an agent environment provides, and the runner of its hooks."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Mapping, TextIO

from .agent import Services
from .entry import Message
from .payload import read_object

_WAKE = 2
_REPEAT = ("FlowKit stopped this edit once so that you can ask first. Repeat it when the owner has decided; until "
           "then it will not be registered.")


@dataclass(frozen=True)
class Reply:
    """The answer to one hook event.

    ``output`` is the JSON object for the host. ``wake`` is a text that must reach an agent that is
    not working at the moment. ``confirm`` is called after the answer was written, ``finish`` at the end, also
    when it could not be written.
    """

    output: Mapping[str, Any] | None = None
    wake: str = ""
    confirm: Callable[[], None] | None = None
    finish: Callable[[], None] | None = None


class Host:
    """An agent environment. The defaults describe one that tells the MCP server nothing."""

    name: str = ""
    # The longest a single MCP call may take before the host gives up on it, in seconds.
    call_seconds: int | None = None
    # Extra ``_meta`` of a tool, by command name.
    tool_meta: Mapping[str, Mapping[str, Any]] = MappingProxyType({})
    # Whether the wrapper puts the session key into every tool call itself, so that its agents never see one.
    fills_session_key: bool = False

    def hook(self, event: str, payload: Mapping[str, Any], services: Services) -> Reply:
        """Answer a hook event. Events the wrapper does not use get an empty reply."""
        return Reply()

    def call_key(self, meta: Mapping[str, Any]) -> str | None:
        """Return the session key the host itself attached to an MCP request."""
        return None

    def process_key(self, environ: Mapping[str, str]) -> str | None:
        """Return the session key of the conversation that started this process, an MCP server or a shell."""
        return None

    def process_folder(self, environ: Mapping[str, str]) -> Path | None:
        """Return the folder the MCP server was started for, when it says something about the project."""
        return Path.cwd()


def context_reply(event: str, message: Message, **fields: Any) -> Reply:
    """Give a text to the model in the JSON shape that Claude Code and Codex share."""
    values = {**({"additionalContext": message.text} if message.text else {}),
              **{name: value for name, value in fields.items() if value is not None}}
    if not values:
        return Reply()
    return Reply({"hookSpecificOutput": {"hookEventName": event, **values}}, confirm=message.confirm)


def refuse_once(reason: str) -> Reply:
    """Stop an edit so that the agent reads the reason before it changes anything.

    Both hosts hand additional context over only together with the result of the tool. The kernel
    gives the reason once, so the agent may repeat the edit.
    """
    if not reason:
        return Reply()
    return Reply({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                         "permissionDecisionReason": f"{reason}\n\n{_REPEAT}"}})


def _write(reply: Reply, stdout: TextIO, stderr: TextIO) -> None:
    if reply.output is not None:
        stdout.write(json.dumps(reply.output) + "\n")
        stdout.flush()
    if reply.wake:
        stderr.write(reply.wake + "\n")
        stderr.flush()
    if reply.confirm is not None:
        reply.confirm()


def run_hook(host: Host, event: str | None, services: Services, stdin: TextIO, stdout: TextIO, stderr: TextIO) -> int:
    """Handle one event and return the exit code. A failure is reported and never blocks the host."""
    try:
        payload = read_object(stdin.read())
        reply = host.hook(event or str(payload.get("hook_event_name", "")), payload, services)
        try:
            _write(reply, stdout, stderr)
        finally:
            if reply.finish is not None:
                reply.finish()
    except Exception as exc:  # The host shows it to the person; the work of the agent goes on.
        print(f"flowkit hook: {exc}", file=stderr)
        return 1
    return _WAKE if reply.wake else 0
