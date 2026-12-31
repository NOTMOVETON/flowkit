"""The little that contexts read from maps: folders, descriptions, and whether a note exists."""

from __future__ import annotations

from typing import Any

from ..errors import KernelError
from ..extensions.model import CORE_ID
from ..io.paths import within
from ..project.tree import Instance
from ..schema import Contract
from ..storage.api import StorageService, parse_ref


def folders(storage: StorageService, instance: Instance) -> dict[str, str]:
    """Return the described folders of an instance with their descriptions."""
    return {path: folder.about or "" for path, folder in storage.maps.of(instance).folders.items()}


def description_of(storage: StorageService, instance: Instance) -> str:
    """Return what a list says about an instance.

    An instance of Core that says nothing about itself has the description that the map around it
    gives its folder.
    """
    if instance.config.description or instance.extension.id != CORE_ID:
        return instance.description
    outer = storage.project.owner_of_path(instance.path) if instance.path != "." else None
    around = storage.maps.all().get(outer) if outer else None
    folder = around.folders.get(within(storage.project.path_of(str(outer)), instance.path)) if around else None
    return folder.about if folder is not None and folder.about else instance.description


def require_notes(storage: StorageService, contract: Contract, values: dict[str, Any], base: Instance | None) -> None:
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
            _require(storage, value, base, field)
        elif isinstance(items, dict) and items.get("format") == "reference" and isinstance(value, list):
            for item in value:
                _require(storage, item, base, field)


def _require(storage: StorageService, reference: object, base: Instance | None, field: str) -> None:
    """Require a registered note. The text of an older edition need not be available."""
    ref = parse_ref(reference)
    if base is not None:
        owner = storage.owner_of(base, ref)
    elif ref.address is not None:
        owner = storage.project.instance(ref.address)
    else:
        raise KernelError("invalid_note_reference", f"{field}: expected address:id or address:id@edition, not "
                          f"{reference!r}.", field=field, reference=reference)
    content = storage.maps.of(owner)
    path = content.paths.get(ref.id)
    if path is None or (ref.edition or 0) > content.files[path].edition:
        raise KernelError("unknown_note", f"{field}: {owner.address} has no note {reference!r} in its map.",
                          field=field, reference=reference)
