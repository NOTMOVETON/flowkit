"""Say in words what changed and what the hooks did."""

from __future__ import annotations

from typing import Any, Mapping

from ..context.document import fenced, fenced_value, one_line
from ..schema import json_text
from ..storage.api import Ref

_DIFF_LINES = 80
_RESULT_LENGTH = 1000
_EVENTS = {"new": "is new", "changed": "changed", "accepted": "changed", "moved": "moved and changed",
           "found": "changed, not registered"}


def _name(node: Mapping[str, Any]) -> str:
    return f"`{Ref(node['id'], node['instance'])}` ({node['path']})"


def shown_diff(diff: str) -> str:
    """Put a difference into a block and say how much of a long one was left out."""
    lines = diff.splitlines()
    more = f"\n\n{len(lines) - _DIFF_LINES} more lines are not shown." if len(lines) > _DIFF_LINES else ""
    return fenced("\n".join(lines[:_DIFF_LINES]), "diff") + more


def _outcome(effect: Mapping[str, Any]) -> str:
    """Tell in one line what a rule gives besides a difference or a result."""
    if "problem" in effect:
        what = f"operation `{effect['operation']}`" if "operation" in effect else "change hook"
        return f"The {what} failed: {one_line(effect['problem']['message'])}"
    if effect["action"] == "hint":
        return effect["hint"]
    if effect["action"] == "operation":
        files = [f"{label} {', '.join(effect[key])}" for key, label in (
            ("registered", "edited and registered"), ("unregistered", "left for you to register"),
            ("changed_meanwhile", "changed meanwhile, but not named by the operation, so maybe by somebody else:"))
            if key in effect]
        return f"The operation `{effect['operation']}` ran" + (f"; {'; '.join(files)}" if files else "") + "."
    return ""


def effect_line(effect: Mapping[str, Any]) -> str:
    """Describe an effect in one line."""
    text = one_line(_outcome(effect))
    if effect["action"] == "notify" and not text:
        text = f"`check {effect['instance']}` shows the difference."
    if effect.get("result"):
        text += f" {one_line(json_text(effect['result']), _RESULT_LENGTH)}"
    return f"- {_name(effect)} {_EVENTS[effect['event']]}. {text}"


def effect_text(effect: Mapping[str, Any]) -> str:
    """Describe an effect completely, with its difference or result."""
    return "\n\n".join([f"{_name(effect)} {_EVENTS[effect['event']]}.", *_details(effect)])


def _details(effect: Mapping[str, Any]) -> list[str]:
    parts = [_outcome(effect)]
    if effect["action"] == "notify" and "problem" not in effect:
        parts.append(shown_diff(effect["diff"]) if effect["diff"] else _no_diff(effect["event"]))
    if effect.get("result"):
        parts.append(fenced_value(effect["result"]))
    return [part for part in parts if part]


def _no_diff(event: str) -> str:
    return "Read the file." if event == "new" else "The difference cannot be shown. Read the file."


def change_text(seen: Mapping[str, Any]) -> str:
    """Write the message about a note that ``wait`` or ``changed`` found, with its effects."""
    if not seen["changed"]:
        return ""
    name, command = _name(seen), f"{seen['instance']} {seen['id']}"
    if seen.get("missing"):
        parts = [f"The file of {name} is gone. Ask the owner whether to restore it with `revert {command}` or to "
                 f"`forget {command}`."]
    elif "previous_path" in seen:
        parts = [f"{name} moved here from {seen['previous_path']}. Its text is the same."]
    else:
        state = (f"It is registered as edition {seen['edition']}." if seen["registered"] else
                 f"The edit is not registered. If it is yours, `register {seen['instance']} {seen['path']}`; otherwise "
                 "ask the owner whether to `accept` or `revert` it.")
        parts = [f"{name} changed. {state}", shown_diff(seen["diff"]) if seen["diff"] else _no_diff("changed")]
    if seen.get("dependents"):
        parts.append("These notes rely on it: " + ", ".join(
            f"`{note}`" for note in dict.fromkeys(item["note"] for item in seen["dependents"])) + ".")
    for effect in seen["effects"]:
        if "action" not in effect:
            continue
        if (effect["instance"], effect["id"]) != (seen["instance"], seen["id"]):
            parts.append(effect_text(effect))
        elif effect["action"] != "notify" or "problem" in effect:
            parts += _details(effect)
    return "\n\n".join(parts)
