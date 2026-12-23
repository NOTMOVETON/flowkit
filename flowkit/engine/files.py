"""Confined project files, strict mappings and durable single-file publication."""

from __future__ import annotations

from contextlib import contextmanager
import errno
import fcntl
import os
from pathlib import Path
import secrets
import stat
from typing import Iterator

from flowkit.runtime import yamlio
from flowkit.runtime.errors import FlowError
from flowkit.runtime.paths import local_path

from .model import EngineError

MAX_FILE_BYTES = 16 * 1024 * 1024
_DIR_FLAGS = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW


def _parts(path: str) -> tuple[str, ...]:
    try:
        parts = local_path(path).parts
    except FlowError as exc:
        raise EngineError("invalid_path", "Expected an owner-relative path.", path=path) from exc
    if "/".join(parts) != path:
        raise EngineError("invalid_path", "Use a normalized relative path.", path=path)
    return parts


def _io_error(exc: OSError, path: str) -> EngineError:
    if exc.errno == errno.ENOENT:
        return EngineError("missing_file", f"Missing file or directory: {path}", path=path)
    if exc.errno in {errno.ENOTDIR, errno.ELOOP, errno.EISDIR, errno.ENXIO, errno.ENAMETOOLONG}:
        return EngineError("invalid_path", f"Invalid file or directory: {path}", path=path)
    return EngineError("file_error", f"Cannot access {path}: {exc.strerror}", path=path)


@contextmanager
def _directory(root: Path, parts: tuple[str, ...], *, create: bool = False) -> Iterator[int]:
    """Resolve each segment from an open parent, including directories we create."""
    current = os.open(root, _DIR_FLAGS)
    try:
        for name in parts:
            if create:
                try:
                    os.mkdir(name, 0o700, dir_fd=current)
                except FileExistsError:
                    pass
                else:
                    os.fsync(current)
            child = os.open(name, _DIR_FLAGS, dir_fd=current)
            os.close(current)
            current = child
        yield current
    finally:
        os.close(current)


def _require_regular(info: os.stat_result, path: str) -> None:
    if not stat.S_ISREG(info.st_mode):
        raise EngineError("invalid_path", f"Expected a regular file: {path}", path=path)


def ensure_dir(root: Path, relative: str) -> Path:
    try:
        with _directory(root, _parts(relative), create=True):
            return root / relative
    except OSError as exc:
        raise _io_error(exc, relative) from exc


def read_bytes(root: Path, path: str, *, max_bytes: int = MAX_FILE_BYTES,
               reject_hardlinks: bool = False) -> bytes:
    parts = _parts(path)
    try:
        with _directory(root, parts[:-1]) as folder:
            fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
            try:
                info = os.fstat(fd)
                _require_regular(info, path)
                if reject_hardlinks and info.st_nlink != 1:
                    raise EngineError("invalid_path", "Expected a file with one link.", path=path)
                if info.st_size <= max_bytes:
                    with os.fdopen(fd, "rb", closefd=False) as stream:
                        data = stream.read(max_bytes + 1)
                    if len(data) <= max_bytes:
                        return data
                raise EngineError("file_too_large", f"File exceeds {max_bytes} bytes.", path=path)
            finally:
                os.close(fd)
    except OSError as exc:
        raise _io_error(exc, path) from exc


def read_text(root: Path, path: str, *, max_bytes: int = MAX_FILE_BYTES,
              reject_hardlinks: bool = False) -> str:
    try:
        return read_bytes(root, path, max_bytes=max_bytes, reject_hardlinks=reject_hardlinks).decode("utf-8")
    except UnicodeError as exc:
        raise EngineError("invalid_utf8", f"Expected UTF-8 text: {path}", path=path) from exc


def list_entries(root: Path, relative: str) -> list[str]:
    parts = _parts(relative)
    try:
        with _directory(root, parts) as folder:
            return sorted(os.listdir(folder))
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise _io_error(exc, relative) from exc


def write_text(root: Path, path: str, text: str, *, exclusive: bool = False) -> None:
    """Publish a complete file in the same directory. Exclusive publication never replaces."""
    parts = _parts(path)
    try:
        payload = text.encode("utf-8")
    except UnicodeError as exc:
        raise EngineError("invalid_utf8", f"Expected UTF-8 text: {path}", path=path) from exc
    if len(payload) > MAX_FILE_BYTES:
        raise EngineError("file_too_large", f"File exceeds {MAX_FILE_BYTES} bytes.", path=path)
    try:
        with _directory(root, parts[:-1], create=True) as folder:
            dest = parts[-1]
            try:
                info = os.stat(dest, dir_fd=folder, follow_symlinks=False)
            except FileNotFoundError:
                mode = 0o600
            else:
                _require_regular(info, path)
                if exclusive:
                    raise EngineError("already_exists", f"File already exists: {path}", path=path)
                mode = info.st_mode & 0o777
            tmp = ".flowkit-write-" + secrets.token_hex(16)
            fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=folder)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(payload)
                    stream.flush()
                    os.fchmod(stream.fileno(), mode)
                    os.fsync(stream.fileno())
                if exclusive:
                    os.link(tmp, dest, src_dir_fd=folder, dst_dir_fd=folder, follow_symlinks=False)
                    os.unlink(tmp, dir_fd=folder)
                else:
                    os.replace(tmp, dest, src_dir_fd=folder, dst_dir_fd=folder)
                os.fsync(folder)
            finally:
                try:
                    os.unlink(tmp, dir_fd=folder)
                except FileNotFoundError:
                    pass
    except FileExistsError as exc:
        raise EngineError("already_exists", f"File already exists: {path}", path=path) from exc
    except OSError as exc:
        raise _io_error(exc, path) from exc


@contextmanager
def project_lock(root: Path) -> Iterator[None]:
    """Serialize cooperating publishers without placing a lock inside any package."""
    try:
        with _directory(root, (".flowkit", "engine"), create=True) as folder:
            fd = os.open("project.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                         0o600, dir_fd=folder)
    except OSError as exc:
        raise _io_error(exc, ".flowkit/engine/project.lock") from exc
    try:
        status = os.fstat(fd)
        _require_regular(status, "project.lock")
        if status.st_nlink != 1:
            raise EngineError("invalid_path", "The project lock must have a single link.")
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _unicode_scalars(value):
    """Combine valid surrogate pairs left by the YAML reader in escaped JSON."""
    if isinstance(value, str):
        return value.encode("utf-16-le", errors="surrogatepass").decode("utf-16-le")
    if isinstance(value, list):
        return [_unicode_scalars(item) for item in value]
    if isinstance(value, dict):
        normalized = {_unicode_scalars(k): _unicode_scalars(v) for k, v in value.items()}
        if len(normalized) != len(value):
            raise EngineError("invalid_yaml", "Duplicate Unicode key in a mapping.")
        return normalized
    return value


def load_yaml(text: str, *, source: str | None = None) -> dict:
    try:
        value = yamlio.load(text, source=source)
    except FlowError as exc:
        raise EngineError(exc.code, "Invalid YAML: " + exc.message, **exc.details) from exc
    if not isinstance(value, dict):
        raise EngineError("invalid_yaml", "Expected a YAML mapping.", source=source)
    # YAML double-quoted escapes can introduce unpaired Unicode surrogates
    # even when the file itself decoded as UTF-8.
    if "\\u" in text or "\\U" in text:
        try:
            value = _unicode_scalars(value)
        except UnicodeError as exc:
            raise EngineError("invalid_yaml", "Invalid Unicode escape.", source=source) from exc
    return value


def read_yaml(root: Path, path: str) -> dict:
    return load_yaml(read_text(root, path), source=path)


def dump_yaml(data: dict) -> str:
    try:
        return yamlio.dump(data)
    except FlowError as exc:
        raise EngineError(exc.code, exc.message, **exc.details) from exc
