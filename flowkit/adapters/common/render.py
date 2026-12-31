"""Show the result of a command to a reader."""

from __future__ import annotations

from typing import Any, Mapping

from flowkit.kernel import api


def result_text(result: Mapping[str, Any]) -> str:
    """Return the text of an answer, or the fields of a result as YAML."""
    if isinstance(result.get("text"), str):
        return result["text"].rstrip("\n")
    return api.dump({key: value for key, value in result.items() if key != "ok"}).rstrip("\n")


def error_text(error: Mapping[str, Any]) -> str:
    """Return an error on one line with its code first, followed by its details as YAML."""
    line = f"{error['code']}: {error['message']}"
    return f"{line}\n{api.dump(error['details'])}".rstrip("\n") if error.get("details") else line
