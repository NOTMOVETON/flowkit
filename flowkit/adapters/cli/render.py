"""Print the result of a command."""

from __future__ import annotations

import json
from typing import Any

from flowkit.kernel import api

from ..common.render import result_text


def render(result: dict[str, Any], *, machine: bool) -> str:
    """Format a result: JSON for programs; for readers its text, else YAML."""
    if machine:
        return json.dumps(result, ensure_ascii=False, allow_nan=False)
    return result_text(result) if result["ok"] else api.dump({"error": result["error"]}).rstrip("\n")
