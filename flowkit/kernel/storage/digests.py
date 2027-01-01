"""Digests of files, recomputed only when the file system says that a file changed."""

from __future__ import annotations

import json
from pathlib import Path
import time
from typing import Any

from ..errors import KernelError
from ..io.content import read_content
from ..io.files import checked_path, read_text, write_text

CACHE = ".flowkit/digests.json"
_CACHE_FORMAT = 1
# A file written this recently may change again without a visible change of its times.
SETTLED_NS = 2_000_000_000


class Digests:
    """Digests of files below the project root, remembered between commands.

    A digest is trusted while size, modification time and change time stay the same. The change
    time also reveals edits by programs that restore the modification time.
    """

    def __init__(self, root: Path) -> None:
        self.root = root
        self._known: dict[str, list[Any]] | None = None
        self._changed = False

    def of(self, path: str) -> str | None:
        """Return the digest of a file, or ``None`` when no regular file is there."""
        known = self._load()
        try:
            status = checked_path(self.root / path, directory=False).lstat()
        except FileNotFoundError:
            return self._forget(path)
        except OSError as exc:
            raise KernelError("file_error", f"Cannot access {path}: {exc.strerror}", path=path) from exc
        except KernelError as exc:
            if exc.code not in ("missing_file", "invalid_path"):
                raise
            return self._forget(path)
        stamp = [status.st_size, status.st_mtime_ns, status.st_ctime_ns]
        record = known.get(path)
        if isinstance(record, list) and record[:-1] == stamp and isinstance(record[-1], str):
            return record[-1]
        now = time.time_ns()
        content = read_content(self.root, path)
        digest = content.digest if content is not None else None
        settled = max(status.st_mtime_ns, status.st_ctime_ns) < now - SETTLED_NS
        if digest is not None and settled:
            known[path] = [*stamp, digest]
            self._changed = True
        else:
            self._forget(path)
        return digest

    def save(self) -> None:
        """Keep what was learned for the next command. Losing it only costs time."""
        if self._changed:
            try:
                write_text(self.root, CACHE, json.dumps({"format": _CACHE_FORMAT, "files": self._load()},
                                                        ensure_ascii=False))
            except KernelError:
                pass
            self._changed = False

    def _forget(self, path: str) -> None:
        self._changed |= self._load().pop(path, None) is not None

    def _load(self) -> dict[str, list[Any]]:
        if self._known is None:
            try:
                data = json.loads(read_text(self.root, CACHE))
            except (KernelError, ValueError, RecursionError):
                data = None
            files = data.get("files") if isinstance(data, dict) and data.get("format") == _CACHE_FORMAT else None
            self._known = files if isinstance(files, dict) else {}
        return self._known
