"""Keep the context delivery handshake at the edge of each transport."""

from collections.abc import Callable
import json
import math
from pathlib import Path


def read_payload(text: str) -> object:
    """Keep ambiguous identities and non-finite fields out of engine requests."""
    def number(token: str) -> float:
        value = float(token)
        if not math.isfinite(value):
            raise ValueError("Invalid JSON number")
        return value

    def mapping(pairs: list[tuple[str, object]]) -> dict:
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate JSON key")
        return result

    return json.loads(text, parse_constant=number, parse_float=number, object_pairs_hook=mapping)


def call(
    root: Path, thread: str, op: str, args: dict
) -> tuple[dict, Callable[[], None] | None]:
    from flowkit.engine.api import dispatch

    result = dict(dispatch(root, thread, op, args))
    if op not in {"open", "brief"}:
        # Extension results own all their fields, including "delivered".
        return result, None
    delivery = result.pop("delivered", None)
    if not result.get("ok") or not delivery:
        return result, None

    def acknowledge() -> None:
        receipt = dispatch(root, thread, "acknowledge", {"delivered": delivery})
        if not receipt.get("ok"):
            raise RuntimeError("The engine could not record delivery of this context.")

    return result, acknowledge
