"""Read JSON from a host strictly and pick checked fields out of it."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Mapping


class InvalidPayload(ValueError):
    """The host sent something else than its documentation says."""


def read_object(text: str) -> dict[str, Any]:
    """Parse one JSON object without repeated keys, which could hide another identity, or infinities."""
    try:
        value = json.loads(text, object_pairs_hook=_mapping, parse_float=_number, parse_constant=_number)
    except (ValueError, RecursionError) as exc:
        raise InvalidPayload("Expected one JSON object.") from exc
    if not isinstance(value, dict):
        raise InvalidPayload("Expected one JSON object.")
    return value


def _number(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise ValueError(token)
    return value


def _mapping(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("A key is repeated.")
    return result


def text_field(payload: Mapping[str, Any], name: str) -> str:
    """Return a required text field."""
    value = payload.get(name)
    if not isinstance(value, str) or not value:
        raise InvalidPayload(f"The event has no {name}.")
    return value


def folder_field(payload: Mapping[str, Any], name: str = "cwd") -> Path:
    """Return a required absolute folder."""
    value = text_field(payload, name)
    if "\0" in value or not Path(value).is_absolute():
        raise InvalidPayload(f"The event has no absolute {name}.")
    return Path(value)
