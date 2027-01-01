"""Descriptions of where an extension's files came from."""

from __future__ import annotations

from hashlib import sha256
from typing import Any

from ..schema import json_text
from .model import Extension
from .sources import BUNDLED, Sources
from .store import ExtensionStore, Installed


def source_digest(extension: Extension, description: dict[str, Any]) -> str:
    """Bind the source and contact to the opened copy without keeping either in the project database."""
    identity = [extension.origin, description, extension.digest or extension.manifest]
    return sha256(json_text(identity).encode()).hexdigest()


def describe_installed(sources: Sources, record: Installed) -> dict[str, str]:
    """Describe the installed version using the source recorded when it was installed."""
    registered = sources.find(record.source)
    kind = registered.name if registered is not None else "unknown"
    return {"extension": record.ref, "kind": kind, **({"source": record.source} if kind != BUNDLED else {})}


def source_description(store: ExtensionStore, sources: Sources, extension: Extension) -> dict[str, Any]:
    """Describe an extension's source and its contact for feedback, if it has one."""
    if extension.origin == "installed":
        record = store.index().get(extension.ref)
        if record is None:
            raise store.not_installed(extension.ref)
        result = describe_installed(sources, record)
    else:
        result = {"extension": extension.ref, "kind": extension.origin}
        if extension.origin == "working":
            result["path"] = str(extension.root)
    if "feedback" in extension.manifest:
        result["feedback"] = extension.manifest["feedback"]
    return result
