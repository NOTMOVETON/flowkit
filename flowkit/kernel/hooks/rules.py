"""Which ``on_change`` rule applies to a file."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Any, Mapping

from ..extensions.model import Extension
from ..project.tree import Instance
from ..storage.api import InstanceMap

# "notify", {"hint": text} or {"operation": name}; a mapping may have "urgent": True too.
Rule = str | Mapping[str, Any]


def effective_rule(core: Extension, instance: Instance, content: InstanceMap, path: str) -> Rule | None:
    """Return the most specific rule for a registered file: its own, the nearest folder's or the type's."""
    entry = content.files[path]
    found = entry.on_change or folder_rule(content, path)
    if found:
        return found
    for types in (instance.extension.manifest["types"], instance.config.types, core.manifest["types"]):
        if entry.type in types:
            return types[entry.type].get("on_change")
    return None


def folder_rule(content: InstanceMap, path: str) -> Rule | None:
    """Return the rule of the nearest described folder around a file, registered or not."""
    for parent in PurePosixPath(path).parents:
        folder = content.folders.get(str(parent))
        if folder is not None and folder.on_change:
            return folder.on_change
    return None


def has_rules(core: Extension, instance: Instance, content: InstanceMap) -> bool:
    """Tell whether a folder or a registered file of an instance has a rule."""
    return any(folder.on_change for folder in content.folders.values()) or any(
        effective_rule(core, instance, content, path) for path in content.files)


def is_urgent(rule: Rule | None) -> bool:
    """Tell whether an agent should handle a change with this rule at once."""
    return isinstance(rule, Mapping) and bool(rule.get("urgent"))
