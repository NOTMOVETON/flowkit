"""Say in words what a person has just allowed. The commands themselves are defined by the kernel."""

from __future__ import annotations

from typing import Any, Mapping


def approval_text(command: str, args: Mapping[str, Any], result: Mapping[str, Any]) -> str:
    """Describe the approval a command granted; empty for commands that grant none."""
    if command in ("init", "allow"):
        return f"You allowed FlowKit to give the texts of the project {result['root']} to agents on this computer."
    if command == "allow-path":
        return f"You allowed the project {result['root']} to use files in {result['path']}, outside its own folder."
    if command == "config" and args.get("key") == "search.external" and args.get("value") is True:
        return "You allowed FlowKit to send note texts to the embedding service of your settings."
    operations = result.get("approved_operations")
    if operations:
        subject = result.get("extension", "the extension")
        place = f" in {result['path']}, now and after any change" if "path" in result else ""
        listed = "\n".join(f"  {item['name']} ({item['handler']}): {item['description']}" for item in operations)
        return f"You allowed agents to run these operations of {subject}{place} as programs on this computer:\n{listed}"
    return ""
