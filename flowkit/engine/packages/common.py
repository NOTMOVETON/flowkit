"""Small shared validators for the extension format and its resource names."""
from __future__ import annotations

import re
from collections.abc import Iterable

from ..files import read_text
from ..model import EngineError, Package

_NAME = re.compile(r"[a-z][a-z0-9_-]*")
_VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")


def name(value: object, label: str) -> str:
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        raise EngineError("invalid_name", f"Use a lowercase name for {label}.", field=label)
    return value


def version(value: object, label: str = "version") -> str:
    if not isinstance(value, str) or not _VERSION.fullmatch(value):
        raise EngineError("invalid_version", f"Use an exact X.Y.Z version for {label}.", field=label)
    return value


def reference(value: object, label: str = "package") -> str:
    if isinstance(value, str):
        package, _, release = value.partition("@")
        if _NAME.fullmatch(package) and _VERSION.fullmatch(release):
            return value
    raise EngineError("invalid_reference", f"Expected name@X.Y.Z in {label}.", field=label)


def mapping(value: object, label: str) -> dict:
    if not isinstance(value, dict) or not all(isinstance(k, str) for k in value):
        raise EngineError("invalid_value", f"Expected a string-keyed mapping in {label}.", field=label)
    return value


def string(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EngineError("invalid_value", f"Expected nonempty text in {label}.", field=label)
    return value


def fields(node: dict, allowed: set[str], label: str, *, required: Iterable[str] = ()) -> None:
    mapping(node, label)
    unexpected = sorted(node.keys() - allowed)
    missing = sorted(set(required) - node.keys())
    if unexpected or missing:
        issues = []
        if unexpected:
            issues.append("unknown " + ", ".join(unexpected))
        if missing:
            issues.append("missing " + ", ".join(missing))
        raise EngineError(
            "invalid_fields", f"Invalid {label} fields ({', '.join(issues)}).",
            field=label, unknown=unexpected, missing=missing,
        )


def excluded(component: str) -> bool:
    return component.startswith(".") or component in {"__pycache__", "node_modules"}


def read_package(package: Package, rel: str) -> str:
    """Read only resources that can be present in a published package payload."""
    if not isinstance(rel, str) or any(excluded(part) for part in rel.split("/")):
        raise EngineError("invalid_path", "Choose a resource inside the extension.", ref=package.ref)
    return read_text(package.root, rel)
