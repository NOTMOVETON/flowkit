"""Say in a few lines what the kernel reports about notes that are edited."""

from __future__ import annotations

from textwrap import indent
from typing import Any, Iterable, Mapping

from flowkit.kernel import api


def registration_text(result: Mapping[str, Any]) -> str:
    """Describe what deserves attention in the result of ``register``; empty when nothing does."""
    blocks = ["\n".join([f"- `{note['id']}` ({note['path']}, edition {note['edition']})",
                         *(f"  - {line}" for line in lines)])
              for note in result["notes"] if (lines := list(_findings(note)))]
    blocks += [f"- {text}" for effect in result.get("effects", ()) if (text := _effect(effect))]
    if not blocks:
        return ""
    return "\n".join([f"FlowKit registered the edit in `{result['instance']}`. The kernel reports:", *blocks])


def failure_text(file: str, error: Mapping[str, Any]) -> str:
    """Tell that an edit could not be registered."""
    return (f"FlowKit could not register {file}: {error['message']} ({error['code']}). "
            "The file itself is saved.")


def outside_text(found: Mapping[str, Any]) -> str:
    """Tell an agent that a note it is about to edit was changed by somebody else."""
    outside = found["outside"]
    parts = [f"{outside['path']} in `{found['instance']}` was changed since it was registered, and not by you."]
    if outside.get("diff"):
        more = outside.get("diff_lines_not_shown")
        parts.append(indent(outside["diff"], "    ") + (f"\n    … {more} more lines" if more else ""))
    return "\n\n".join([*parts, outside["choices"]])


def _findings(note: Mapping[str, Any]) -> Iterable[str]:
    if "unlinked_prose" in note:
        targets = ", ".join(f"`{item['target']}` (line {item['line']})" for item in note["unlinked_prose"])
        yield f"the text links to {targets} without a relation in the map; `link` adds one"
    if "broken_prose" in note:
        yield "links in the text lead nowhere: " + ", ".join(
            f"{item['link']} (line {item['line']}, {item['reason']})" for item in note["broken_prose"])
    if "stale_prose" in note:
        yield "texts still link to the old path: " + ", ".join(
            f"`{item['note']}` (line {item['line']})" for item in note["stale_prose"])
    if "dependents" in note:
        yield "notes that link to it: " + ", ".join(_dependent(item) for item in note["dependents"])


def _dependent(item: Mapping[str, Any]) -> str:
    pinned = f", pinned to edition {item['pinned']}" if "pinned" in item else ""
    return f"`{item['note']}` ({item['relation']}{pinned})"


def _effect(effect: Mapping[str, Any]) -> str:
    """Tell what a change rule asks of the agent. Its own difference is no news to it."""
    if "problem" in effect and "action" not in effect:
        return effect["problem"]["message"]
    where = f"change rule of `{effect['id']}`" if "id" in effect else "change rule"
    if "problem" in effect:
        return f"{where} failed: {effect['problem']['message']} ({effect['problem']['code']})"
    if "hint" in effect:
        return f"{where}: {effect['hint']}"
    if "operation" not in effect:
        return ""
    told = f"{where} ran the operation `{effect['operation']}`"
    for key, label in (("registered", "it edited"), ("unregistered", "left for you to register")):
        if key in effect:
            told += f"; {label}: {', '.join(effect[key])}"
    if effect.get("result"):
        told += "\n" + indent(api.dump(effect["result"]).rstrip(), "  ")
    return told
