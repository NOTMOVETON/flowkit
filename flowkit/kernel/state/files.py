"""Read the YAML files of the state and of the archive."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..errors import KernelError
from ..io import yaml
from ..io.files import read_text
from ..io.paths import anchored


def read_state_file(root: Path, path: Path, load: Callable[[dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
    """Return the content ``load`` finds in a file; an absent or empty file has none.

    Whatever is wrong with the file is ``invalid_state`` with the cause under ``reason``.
    """
    try:
        data = yaml.load_value(read_text(*anchored(root, path)), source=str(path))
        if data is None:
            return {}
        if not isinstance(data, dict):
            raise KernelError("invalid_value", "Expected a mapping.")
        return load(data)
    except KernelError as exc:
        if exc.code == "missing_file":
            return {}
        raise KernelError("invalid_state", f"{path}: {exc.message}", path=str(path), reason=exc.as_dict()) from exc
