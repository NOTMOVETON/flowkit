"""The bytes of notes: digests, removal and differences."""

from __future__ import annotations

from dataclasses import dataclass
import difflib
import hashlib
import os
from pathlib import Path
from typing import Mapping

from ..errors import KernelError
from ..io.files import checked_path, read_bytes, write_bytes

_CHUNK = 1024 * 1024


@dataclass(frozen=True)
class Content:
    """A file as it is now. ``data`` is absent for files too large to keep copies of."""

    digest: str
    data: bytes | None


def digest_of(data: bytes) -> str:
    """Return the digest of raw bytes in the form used by maps."""
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _digest_large(path: Path) -> str:
    digest = hashlib.sha256()
    with open(os.open(checked_path(path, directory=False), os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        while chunk := stream.read(_CHUNK):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def read_content(root: Path, path: str) -> Content | None:
    """Read a file below ``root``; ``None`` when no regular file is there."""
    try:
        data = read_bytes(root, path)
    except KernelError as exc:
        if exc.code in ("missing_file", "invalid_path"):
            return None
        if exc.code != "file_too_large":
            raise
        return Content(_digest_large(root / path), None)
    return Content(digest_of(data), data)


def anchored(root: Path, path: Path) -> tuple[Path, str]:
    """Split an absolute path into a base and a relative path; the base is ``root`` when possible.

    Places approved outside the project start at the file system root, so that every ancestor is
    opened without following links.
    """
    base = root if path.is_relative_to(root) else Path(path.anchor)
    return base, path.relative_to(base).as_posix()


def remove_file(root: Path, path: str) -> None:
    """Delete a file and its folder if that becomes empty. A missing file is fine."""
    try:
        target = checked_path(root / path, directory=False)
    except KernelError as exc:
        if exc.code != "missing_file":
            raise
        return
    target.unlink(missing_ok=True)
    if not any(target.parent.iterdir()):
        target.parent.rmdir()


def replace_files(root: Path, contents: Mapping[Path, bytes]) -> None:
    """Write several files, given by absolute path, in order. After a failure put back what was written."""
    before = {path: read_bytes(*anchored(root, path)) if os.path.lexists(path) else None for path in contents}
    begun = []
    try:
        for path, data in contents.items():
            begun.append(path)
            write_bytes(*anchored(root, path), data)
    except BaseException:
        for path in begun:
            old = before[path]
            if old is None:
                remove_file(*anchored(root, path))
            else:
                write_bytes(*anchored(root, path), old)
        raise


def unified_diff(before: bytes, after: bytes, path: str) -> str | None:
    """Compare two texts; ``None`` when one of them is not UTF-8."""
    try:
        old, new = (data.decode("utf-8").splitlines(keepends=True) for data in (before, after))
    except UnicodeError:
        return None
    lines = difflib.unified_diff(old, new, f"registered/{path}", f"current/{path}")
    return "".join(line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n" for line in lines)
