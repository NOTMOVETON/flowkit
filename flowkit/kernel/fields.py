"""Small validators shared by every declared format."""

from __future__ import annotations

from collections.abc import Iterable
import re
from typing import Any

from .errors import KernelError

_NAME = re.compile(r"[a-z][a-z0-9_-]*")
_LOCAL_NAME = re.compile(r"[^\W_][\w-]*")
_NOT_IN_NAME = re.compile(r"[^\w-]+")
_VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")


def is_name(value: object) -> bool:
    """Tell whether a value is a name declared by an extension."""
    return isinstance(value, str) and _NAME.fullmatch(value) is not None


def name(value: object, label: str) -> str:
    """Require a lowercase name, the form used by extensions."""
    if not isinstance(value, str) or not is_name(value):
        raise KernelError("invalid_name", f"Use a lowercase name for {label}, not {value!r}.", field=label)
    return value


def is_local_name(value: object) -> bool:
    """Tell whether a value may name an instance; any alphabet is allowed."""
    return isinstance(value, str) and _LOCAL_NAME.fullmatch(value) is not None


def local_name(value: object, label: str) -> str:
    """Require a name given inside a project; letters of any alphabet are allowed."""
    if not isinstance(value, str) or not is_local_name(value):
        fitting = _fitting_name(value)
        raise KernelError("invalid_name", f"Use letters, digits, '_' and '-' for {label}, not {value!r}"
                          + (f"; {fitting!r} would do." if fitting else "."),
                          field=label, **({"suggestion": fitting} if fitting else {}))
    return value


def _fitting_name(value: object) -> str:
    """Make a valid name from what was given, or nothing when no letter or digit is left."""
    return _NOT_IN_NAME.sub("-", value).strip("-_") if isinstance(value, str) else ""


def version(value: object, label: str) -> str:
    """Require an exact ``X.Y.Z`` version."""
    if not isinstance(value, str) or not _VERSION.fullmatch(value):
        raise KernelError("invalid_version", f"Use an exact X.Y.Z version for {label}.", field=label)
    return value


def version_key(value: str) -> tuple[int, ...]:
    """Order exact versions numerically."""
    return tuple(int(part) for part in value.split("."))


def split_ref(value: object, label: str = "extension") -> tuple[str, str | None]:
    """Split ``id`` or ``id@X.Y.Z``."""
    identifier, at, release = value.partition("@") if isinstance(value, str) else ("", "", "")
    if not _NAME.fullmatch(identifier) or (at and not _VERSION.fullmatch(release)):
        raise KernelError("invalid_reference", f"Expected id or id@X.Y.Z for {label}, not {value!r}.", field=label)
    return identifier, release or None


def mapping(value: object, label: str) -> dict[str, Any]:
    """Require a mapping; an empty YAML value counts as an empty mapping."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise KernelError("invalid_value", f"Expected a mapping in {label}.", field=label)
    return value


def sequence(value: object, label: str) -> list[Any]:
    """Require a list; an empty YAML value counts as an empty list."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise KernelError("invalid_value", f"Expected a list in {label}.", field=label)
    return value


def string(value: object, label: str) -> str:
    """Require nonempty text."""
    if not isinstance(value, str) or not value.strip():
        raise KernelError("invalid_value", f"Expected nonempty text in {label}.", field=label)
    return value


def boolean(value: object, label: str) -> bool:
    """Require ``true`` or ``false``."""
    if type(value) is not bool:
        raise KernelError("invalid_value", f"Expected true or false in {label}.", field=label)
    return value


def distinct_names(value: object, label: str) -> list[str]:
    """Require a list of different extension names."""
    names = [name(item, label) for item in sequence(value, label)]
    if len(set(names)) != len(names):
        raise KernelError("invalid_value", f"Duplicate names in {label}.", field=label)
    return names


def fields(node: dict, allowed: Iterable[str], label: str, *, required: Iterable[str] = ()) -> dict[str, Any]:
    """Require exactly known keys and all required ones."""
    unknown = sorted(node.keys() - set(allowed))
    missing = sorted(set(required) - node.keys())
    if unknown or missing:
        issues = [f"{kind} {', '.join(keys)}" for kind, keys in (("unknown", unknown), ("missing", missing)) if keys]
        raise KernelError("invalid_fields", f"Invalid fields in {label}: {'; '.join(issues)}.",
                          field=label, unknown=unknown, missing=missing)
    return node


def on_change(value: object, label: str) -> str | dict[str, Any]:
    """Require a change rule: ``notify``, ``{hint: text}`` or ``{operation: name}``.

    The last two may have ``urgent: true`` too. What the rule does is always the first key of the result.
    """
    if value == "notify":
        return "notify"
    if isinstance(value, dict) and len(value.keys() - {"urgent"}) == 1:
        urgent = {"urgent": True} if boolean(value.get("urgent", False), f"{label} urgent") else {}
        if "hint" in value:
            return {"hint": string(value["hint"], f"{label} hint"), **urgent}
        if "operation" in value:
            return {"operation": name(value["operation"], f"{label} operation"), **urgent}
    raise KernelError("invalid_value", f"Use notify, {{hint: text}} or {{operation: name}} in {label}; the last two may "
                      "have urgent: true.", field=label)
