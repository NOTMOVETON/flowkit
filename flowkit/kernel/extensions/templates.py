"""Placeholders ``{{task.<field>}}`` in instructions: their form and the check against a contract."""

from __future__ import annotations

import re
from types import MappingProxyType
from typing import Any, Mapping

from ..errors import KernelError

PLACEHOLDER = re.compile(r"\{\{\s*([a-zA-Z_][\w-]*(?:\.[\w-]+)+)\s*\}\}")
# The contract for texts that no brief belongs to, such as an entry: every placeholder is a mistake.
NO_BRIEF: Mapping[str, Any] = MappingProxyType({"additionalProperties": False})


def placeholder_keys(path: str, schema: Mapping[str, Any], name: str) -> list[str]:
    """Return the keys behind ``task.`` after checking them against the contract of the brief.

    ``name`` is the text that has the placeholder. A closed object reveals a misspelled field even
    when no value was given for it.
    """
    head, *keys = path.split(".")
    if head != "task":
        raise KernelError("invalid_template", f"Unknown placeholder {path!r} in {name}. Use task.<field>.",
                          part=name, name=path)
    declared: Any = schema
    for key in keys:
        if not isinstance(declared, Mapping):
            break
        known = declared.get("properties", {})
        if (declared.get("additionalProperties") is False and key not in known
                and not declared.get("patternProperties")):
            raise KernelError("invalid_template", f"{name} uses {path!r}, which the contract does not declare.",
                              part=name, name=path)
        declared = known.get(key)
    return keys


def check_template(text: str, schema: Mapping[str, Any], name: str) -> None:
    """Check every placeholder of a text."""
    for match in PLACEHOLDER.finditer(text):
        placeholder_keys(match[1], schema, name)
