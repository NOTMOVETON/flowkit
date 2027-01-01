"""The bytes of files: digests, differences, removal, and writing several files as one change."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import difflib
import hashlib
import os
from pathlib import Path
from typing import ContextManager, Iterator, Mapping

from ..errors import KernelError
from .files import checked_path, read_bytes, text_bytes, write_bytes
from .paths import anchored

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
        try:
            return Content(_digest_large(root / path), None)
        except FileNotFoundError:
            return None
        except KernelError as error:
            if error.code not in ("missing_file", "invalid_path"):
                raise
            return None
        except OSError as error:
            raise KernelError("file_error", f"Cannot access {path}: {error.strerror}", path=path) from error
    return Content(digest_of(data), data)


def remove_file(root: Path, path: str, *, prune: bool = True) -> None:
    """Delete a file, normally also its folder if that becomes empty. A missing file is fine."""
    try:
        target = checked_path(root / path, directory=False)
    except KernelError as exc:
        if exc.code != "missing_file":
            raise
        return
    target.unlink(missing_ok=True)
    if prune and not any(target.parent.iterdir()):
        target.parent.rmdir()


def replace_texts(root: Path, contents: Mapping[Path, str]) -> None:
    """Check every new text and write all of them through one replacement boundary."""
    with replacing_texts(root, contents):
        pass


def replacing_texts(root: Path, contents: Mapping[Path, str]) -> ContextManager[None]:
    """Check every new text and write all of them, with rollback through the end of the block."""
    return replacing_files(root, {path: text_bytes(str(path), value) for path, value in contents.items()})


def replace_files(root: Path, contents: Mapping[Path, bytes]) -> None:
    """Write files in order and restore their previous contents if publication fails."""
    with replacing_files(root, contents):
        pass


@contextmanager
def replacing_files(root: Path, contents: Mapping[Path, bytes]) -> Iterator[None]:
    """Write files in order. Restore their previous contents if writing or the block fails."""
    before = {path: read_bytes(*anchored(root, path)) if os.path.lexists(path) else None for path in contents}
    folders = {path.parent for path in contents if path.parent.is_dir()}
    begun: list[Path] = []
    try:
        for path, data in contents.items():
            # Publication may fail after the rename, for example when syncing its parent folder.
            begun.append(path)
            write_bytes(*anchored(root, path), data)
        yield
    except BaseException as exc:
        failed = []
        for path in reversed(begun):
            try:
                _restore_file(root, path, before[path], contents[path], prune=path.parent not in folders)
            except (KernelError, OSError):
                failed.append(str(path))
        if failed:
            raise KernelError("file_error", f"File replacement failed and could not restore {', '.join(failed)}. "
                              "Check those files before retrying.", paths=failed) from exc
        raise


def _restore_file(root: Path, path: Path, before: bytes | None, after: bytes, *, prune: bool) -> None:
    base, relative = anchored(root, path)
    if before is None:
        if os.path.lexists(path):
            remove_file(base, relative, prune=prune)
        return
    try:
        current = read_bytes(base, relative, max_bytes=max(len(before), len(after)))
    except KernelError as exc:
        if exc.code != "missing_file":
            raise
        current = None
    if current != before:
        write_bytes(base, relative, before)


def unified_diff(before: bytes, after: bytes, path: str) -> str | None:
    """Compare two texts; ``None`` when one of them is not UTF-8."""
    try:
        old, new = (data.decode("utf-8").splitlines(keepends=True) for data in (before, after))
    except UnicodeError:
        return None
    lines = difflib.unified_diff(old, new, f"registered/{path}", f"current/{path}")
    return "".join(line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n" for line in lines)
