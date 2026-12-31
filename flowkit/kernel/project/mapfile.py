"""The canonical text of ``map.yaml``, format 1.

Only the written form lives here, because connecting an instance creates a map. Reading,
validating and changing maps belongs to :mod:`flowkit.kernel.storage`.
"""

from __future__ import annotations

from typing import Any, Mapping

from ..io import yaml

MAP_FILE = "map.yaml"
FORMAT = 1
_ENTRY_KEYS = ("id", "type", "about", "links", "edition", "digest", "on_change")


def new_map(layout: Mapping[str, str]) -> dict[str, Any]:
    """A map without files whose folders come from the layout of an extension."""
    return {"format": FORMAT, "folders": {path: {"about": about} for path, about in layout.items()}, "files": {}}


def render_map(data: Mapping[str, Any]) -> str:
    """Write a map with keys in the documented order, files sorted and empty values left out."""
    result: dict[str, Any] = {"format": FORMAT}
    if data.get("ignore"):
        result["ignore"] = data["ignore"]
    result["folders"] = {path: _present(node, ("about", "on_change")) for path, node in data["folders"].items()}
    result["files"] = {path: _present(node, _ENTRY_KEYS) for path, node in sorted(data["files"].items())}
    return yaml.dump(result)


def _present(node: Mapping[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    return {key: node[key] for key in keys if node.get(key)}
