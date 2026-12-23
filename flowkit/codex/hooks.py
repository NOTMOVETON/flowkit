"""Translate Codex lifecycle events into FlowKit context delivery."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import TextIO

from . import bootstrap, registry


_SESSION_SOURCES = {"startup", "resume", "clear", "compact", "fork"}
_WORKER_CONTEXT = (
    "FlowKit is available in this worker's active project. Use flowkit_identity "
    "to identify this thread. Open the assigned work with flowkit_open using the "
    "assignment_id provided by the parent. Use flowkit_assignments_resume to find "
    "assignments for this thread if needed. If the parent supplied a skill address "
    "directly, open that exact address with mode='delegated' and the assigned inputs."
)
_INVALID_EVENT = (
    "FlowKit could not read the Codex startup event. "
    "Open the project explicitly with flowkit_open."
)
_OPEN_FAILED = (
    "FlowKit could not open the project. Retry with flowkit_open, "
    "the absolute project path, and full=true."
)


def _context(event: str, text: str) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": event,
            "additionalContext": text,
        }
    }


def _resolve_event(payload: object) -> tuple[dict, Callable[[], None] | None]:
    if not isinstance(payload, dict):
        return {"systemMessage": _INVALID_EVENT}, None

    event = payload.get("hook_event_name")
    if not isinstance(event, str) or not event:
        return {"systemMessage": _INVALID_EVENT}, None
    if event not in ("SessionStart", "SubagentStart"):
        return {}, None

    raw_cwd = payload.get("cwd")
    session_id = payload.get("session_id")
    if (
        not isinstance(raw_cwd, str)
        or "\0" in raw_cwd
        or not Path(raw_cwd).is_absolute()
        or not registry.valid_thread(session_id)
    ):
        return {"systemMessage": _INVALID_EVENT}, None

    if event == "SubagentStart":
        thread = payload.get("agent_id")
        if not registry.valid_thread(thread) or thread == session_id:
            return {"systemMessage": _INVALID_EVENT}, None
    else:
        source = payload.get("source")
        if not isinstance(source, str) or source not in _SESSION_SOURCES:
            return {"systemMessage": _INVALID_EVENT}, None
        thread = session_id

    root = registry.resolve(Path(raw_cwd))
    registry.bind(thread, root)
    if root is None:
        return {}, None

    if event == "SubagentStart":
        return _context(event, _WORKER_CONTEXT), None

    if payload["source"] in {"resume", "clear", "compact"}:
        # A fresh entry alone would leave earlier, now missing parent sections
        # suppressed on later skill opens. Reset only this thread's deliveries.
        reset, _ = bootstrap.call(root, thread, "reset", {})
        if reset.get("ok") is not True:
            return {"systemMessage": _OPEN_FAILED}, None
    result, acknowledge = bootstrap.call(root, thread, "open", {"full": True})
    if result.get("ok") is not True or not isinstance(result.get("text"), str):
        return {"systemMessage": _OPEN_FAILED}, None
    return _context(event, result["text"]), acknowledge


def main(stdin: TextIO, stdout: TextIO) -> int:
    """Handle a single lifecycle event and confirm context after delivery."""
    try:
        payload = bootstrap.read_payload(stdin.read())
    except Exception:
        response, acknowledge = {"systemMessage": _INVALID_EVENT}, None
    else:
        try:
            response, acknowledge = _resolve_event(payload)
        except Exception:
            response, acknowledge = {"systemMessage": _OPEN_FAILED}, None

    try:
        encoded = json.dumps(response) + "\n"
        if stdout.write(encoded) != len(encoded):
            return 1
        stdout.flush()
        if acknowledge is not None:
            acknowledge()
    except Exception:
        return 1
    return 0
