"""Which ``on_change`` rule applies to a note."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Any, Mapping

from ..extensions.model import Extension
from ..io.paths import PROJECT_FILE
from ..project.instance import INSTANCE_FILE
from ..project.mapfile import MAP_FILE
from ..project.tree import Instance, Project
from ..storage.map import InstanceMap
from ..storage.service import Storage

Rule = str | Mapping[str, str]  # "notify", {"hint": text} or {"operation": name}


def effective_rule(core: Extension, instance: Instance, content: InstanceMap, path: str) -> Rule | None:
    """Return the most specific rule for a registered file: its own, the nearest folder's or the type's."""
    entry = content.files[path]
    if entry.on_change:
        return entry.on_change
    for parent in PurePosixPath(path).parents:
        folder = content.folders.get(str(parent))
        if folder is not None and folder.on_change:
            return folder.on_change
    for types in (instance.extension.manifest["types"], instance.config.types, core.manifest["types"]):
        if entry.type in types:
            return types[entry.type].get("on_change")
    return None


def watchlist(storage: Storage) -> list[dict[str, Any]]:
    """List every registered file with a rule. Instances whose map cannot be read are left out."""
    maps, errors = storage.maps.all(), storage.maps.errors
    return [{"path": str(instance.folder / path), "instance": address, "id": entry.id, "on_change": rule}
            for address, instance in storage.project.instances.items() if address not in errors
            for path, entry in maps[address].files.items()
            if (rule := effective_rule(storage.project.core, instance, maps[address], path)) is not None]


def declarations(project: Project) -> list[str]:
    """List the files of a project whose change can change the result of :func:`watchlist`."""
    own = [instance.folder / name for instance in project.instances.values() for name in (INSTANCE_FILE, MAP_FILE)]
    return sorted(map(str, (project.root / PROJECT_FILE, *own)))
