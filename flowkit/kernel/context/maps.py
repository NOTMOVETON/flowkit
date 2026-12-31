"""The little that contexts read from ``map.yaml``: folders, and whether a note exists."""

from __future__ import annotations

import re
from typing import Any

from ..errors import KernelError
from ..fields import mapping
from ..io.files import read_yaml
from ..io.paths import join
from ..project.mapfile import MAP_FILE
from ..project.tree import Instance, Project
from ..schema import Contract

_REFERENCE = re.compile(r"(?:(?P<address>[^:@\s]+):)?(?P<id>[^\W_][\w-]{0,79})(?:@(?P<edition>[1-9][0-9]*))?")


def _read(project: Project, instance: Instance, group: str) -> dict[str, Any]:
    path = join(instance.path, MAP_FILE)
    try:
        return mapping(read_yaml(project.root, path).get(group), f"{path} {group}")
    except KernelError as exc:
        if exc.code == "missing_file":
            return {}
        raise


def folders(project: Project, instance: Instance) -> dict[str, str]:
    """Return the described folders of an instance with their descriptions."""
    return {str(path): str(mapping(node, f"folder {path}").get("about", ""))
            for path, node in _read(project, instance, "folders").items()}


def require_notes(project: Project, contract: Contract, values: dict[str, Any], base: Instance | None) -> None:
    """Check that notes named by inputs exist.

    Inputs that name notes are declared with ``format: reference``, on a text field or on the
    items of a list. ``base`` is the instance that a reference without an address belongs to.
    """
    for field, value in values.items():
        schema = contract.schema.get("properties", {}).get(field)
        if not isinstance(schema, dict):
            continue
        items = schema.get("items")
        if schema.get("format") == "reference":
            _require(project, value, base, field)
        elif isinstance(items, dict) and items.get("format") == "reference" and isinstance(value, list):
            for item in value:
                _require(project, item, base, field)


def _require(project: Project, reference: object, base: Instance | None, field: str) -> None:
    match = _REFERENCE.fullmatch(reference) if isinstance(reference, str) else None
    if match is None or (match["address"] is None and base is None):
        raise KernelError("invalid_note_reference", f"{field}: expected address:id or address:id@edition, not "
                          f"{reference!r}.", field=field, reference=reference)
    owner = project.instance(match["address"]) if match["address"] else base
    assert owner is not None
    if base is not None and not project.visible(base, owner.extension.id):
        raise KernelError("not_visible", f"{field}: notes of {owner.address} cannot be used from {base.address}.",
                          field=field, reference=reference, caller=base.address, extension=owner.extension.id)
    entry = next((node for node in _read(project, owner, "files").values()
                  if isinstance(node, dict) and node.get("id") == match["id"]), None)
    edition = entry.get("edition") if entry else None
    if entry is None or (match["edition"] and (not isinstance(edition, int) or int(match["edition"]) > edition)):
        raise KernelError("unknown_note", f"{field}: {owner.address} has no note {reference!r} in its map.",
                          field=field, reference=reference)
