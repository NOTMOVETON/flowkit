"""Copy only the named examples and keep only a pointer to the host's session record."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from ..errors import KernelError
from ..extensions.approvals import Approvals
from ..io.files import read_text
from ..io.paths import PRIVATE_FOLDERS, relative_path
from ..secrets.api import Mask

MAX_FILES = 8
_MAX_BYTES = 64 * 1024


def copies(root: Path, paths: list[str], approvals: Approvals, mask: Mask) -> list[dict[str, Any]]:
    """Read ordinary UTF-8 files of the approved project, without symbolic links or shared inodes."""
    result = []
    seen: set[str] = set()
    for index, raw in enumerate(paths, 1):
        try:
            path = relative_path(raw)
            if path in seen:
                raise KernelError("invalid_request", f"Example {index} repeats a path. Give each file once.",
                                  copy=index)
            seen.add(path)
            if PRIVATE_FOLDERS.intersection(Path(path).parts):
                raise KernelError("invalid_path", "Choose a file outside private folders.")
            approvals.refuse_private(root / path)
            text = read_text(root, path, max_bytes=_MAX_BYTES, reject_hardlinks=True)
            if "\0" in text:
                raise KernelError("invalid_utf8", "Choose an ordinary text file.")
        except KernelError as exc:
            if exc.code == "invalid_request":
                raise
            raise KernelError(exc.code, f"Check example {index}. Give a regular UTF-8 file of up to 64 KiB "
                              "inside the project, outside private folders, without links.", copy=index) from exc
        result.append({"copy": index, "path": mask.text(path), "text": mask.text(text)})
    return result


def session_details(key: str, info: Mapping[str, str]) -> dict[str, str]:
    """Accept only the wrapper's session fields. Never inspect a transcript or resolve its path."""
    result = {"key": key}
    for field in ("host", "id", "plugin_version"):
        value = info.get(field)
        if isinstance(value, str) and value and len(value) <= 256 and value.isprintable():
            result[field] = value
    path = info.get("transcript_path")
    if ("id" in result and isinstance(path, str) and path.isprintable() and Path(path).is_absolute()
            and ".secrets" not in Path(path).parts and ".." not in Path(path).parts):
        result["transcript_path"] = path
    return result
