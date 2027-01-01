"""Confined project files: no symbolic links, atomic publication, exclusive locks."""

from __future__ import annotations

from contextlib import contextmanager
import errno
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import secrets
import stat
from typing import ContextManager, Iterator

from ..errors import KernelError
from . import yaml
from .paths import relative_path

PROJECT_LOCK = ".flowkit/lock"
_TASKS = ".flowkit/tasks"
MAX_FILE_BYTES = 16 * 1024 * 1024
_DIR_FLAGS = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW


def _parts(path: str) -> tuple[str, ...]:
    normalized = relative_path(path)
    if normalized != path:
        raise KernelError("invalid_path", "Use a normalized relative path.", path=path)
    return () if path == "." else tuple(path.split("/"))


def _file_parts(path: str) -> tuple[str, ...]:
    parts = _parts(path)
    if not parts:
        raise KernelError("invalid_path", "Expected a file path.", path=path)
    return parts


def _io_error(exc: OSError, path: str) -> KernelError:
    if exc.errno == errno.ENOENT:
        return KernelError("missing_file", f"Missing file or directory: {path}", path=path)
    if exc.errno in {errno.ENOTDIR, errno.ELOOP, errno.EISDIR, errno.ENXIO, errno.ENAMETOOLONG}:
        return KernelError("invalid_path", f"Invalid file or directory: {path}", path=path)
    return KernelError("file_error", f"Cannot access {path}: {exc.strerror}", path=path)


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
        raise KernelError("invalid_path", f"Expected a regular file: {path}", path=path)


def ensure_dir(root: Path, relative: str) -> Path:
    """Create a folder and its parents below ``root``."""
    try:
        with _directory(root, _parts(relative), create=True):
            return root / relative
    except OSError as exc:
        raise _io_error(exc, relative) from exc


def path_exists(root: Path, path: str) -> bool:
    """Tell whether a file or directory can be reached below the root without following links."""
    try:
        parts = _parts(path)
        if not parts:
            return True
        with _directory(root, parts[:-1]) as folder:
            mode = os.stat(parts[-1], dir_fd=folder, follow_symlinks=False).st_mode
            return stat.S_ISREG(mode) or stat.S_ISDIR(mode)
    except (OSError, KernelError):
        return False


def publish_directory(root: Path, path: str, stage: Path) -> None:
    """Reserve a new destination below root and move a complete directory into it."""
    parts = _file_parts(path)
    try:
        with _directory(root, parts[:-1], create=True) as parent:
            os.mkdir(parts[-1], 0o700, dir_fd=parent)
            try:
                os.replace(stage, parts[-1], dst_dir_fd=parent)
            except OSError:
                os.rmdir(parts[-1], dir_fd=parent)
                raise
    except FileExistsError as exc:
        raise KernelError("already_exists", f"Choose a new folder: {path} already exists.", path=path) from exc
    except OSError as exc:
        raise _io_error(exc, path) from exc


def read_bytes(root: Path, path: str, *, max_bytes: int = MAX_FILE_BYTES,
               reject_hardlinks: bool = False) -> bytes:
    """Read a regular file below ``root`` without following links."""
    parts = _file_parts(path)
    try:
        with _directory(root, parts[:-1]) as folder:
            fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
            try:
                info = os.fstat(fd)
                _require_regular(info, path)
                if reject_hardlinks and info.st_nlink != 1:
                    raise KernelError("invalid_path", "Expected a file with one link.", path=path)
                if info.st_size <= max_bytes:
                    with os.fdopen(fd, "rb", closefd=False) as stream:
                        data = stream.read(max_bytes + 1)
                    if len(data) <= max_bytes:
                        return data
                raise KernelError("file_too_large", f"{path} is larger than {max_bytes} bytes.", path=path)
            finally:
                os.close(fd)
    except OSError as exc:
        raise _io_error(exc, path) from exc


def read_text(root: Path, path: str, *, max_bytes: int = MAX_FILE_BYTES,
              reject_hardlinks: bool = False) -> str:
    """Read a UTF-8 file below ``root`` without following links."""
    try:
        return read_bytes(root, path, max_bytes=max_bytes, reject_hardlinks=reject_hardlinks).decode("utf-8")
    except UnicodeError as exc:
        raise KernelError("invalid_utf8", f"Expected UTF-8 text: {path}", path=path) from exc


def list_entries(root: Path, relative: str) -> list[str]:
    """List a folder below ``root``; a missing folder is empty."""
    parts = _parts(relative)
    try:
        with _directory(root, parts) as folder:
            return sorted(os.listdir(folder))
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise _io_error(exc, relative) from exc


def write_text(root: Path, path: str, text: str, *, exclusive: bool = False) -> None:
    """Publish a complete UTF-8 file. Exclusive publication never replaces."""
    write_bytes(root, path, text_bytes(path, text), exclusive=exclusive)


def text_bytes(path: str, text: str) -> bytes:
    """Encode a file as UTF-8 and enforce the text size limit before publication."""
    try:
        payload = text.encode("utf-8")
    except UnicodeError as exc:
        raise KernelError("invalid_utf8", f"Expected UTF-8 text: {path}", path=path) from exc
    if len(payload) > MAX_FILE_BYTES:
        raise KernelError("file_too_large", f"{path} is larger than {MAX_FILE_BYTES} bytes.", path=path)
    return payload


def write_bytes(root: Path, path: str, data: bytes, *, exclusive: bool = False, durable: bool = True,
                private: bool = False) -> None:
    """Publish a complete file in the same directory atomically and keep the mode of a file it replaces.

    Exclusive publication never replaces. A cache need not be ``durable``. A ``private`` file can be read by the
    user alone, whatever the mode of the one it replaces.
    """
    parts = _file_parts(path)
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
                    raise KernelError("already_exists", f"File already exists: {path}", path=path)
                mode = 0o600 if private else info.st_mode & 0o777
            tmp = ".flowkit-write-" + secrets.token_hex(16)
            fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=folder)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(data)
                    stream.flush()
                    os.fchmod(stream.fileno(), mode)
                    if durable:
                        os.fsync(stream.fileno())
                if exclusive:
                    os.link(tmp, dest, src_dir_fd=folder, dst_dir_fd=folder, follow_symlinks=False)
                    os.unlink(tmp, dir_fd=folder)
                else:
                    os.replace(tmp, dest, src_dir_fd=folder, dst_dir_fd=folder)
                if durable:
                    os.fsync(folder)
            finally:
                try:
                    os.unlink(tmp, dir_fd=folder)
                except FileNotFoundError:
                    pass
    except FileExistsError as exc:
        raise KernelError("already_exists", f"File already exists: {path}", path=path) from exc
    except OSError as exc:
        raise _io_error(exc, path) from exc


def _open_lock(root: Path, path: str, *, wait: bool = True) -> int:
    """Open a lock file and wait until it is ours; the caller closes it to let it go.

    Without ``wait`` a lock that somebody holds raises ``BlockingIOError``.
    """
    parts = _file_parts(path)
    try:
        with _directory(root, parts[:-1], create=True) as folder:
            fd = os.open(parts[-1], os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                         0o600, dir_fd=folder)
    except OSError as exc:
        raise _io_error(exc, path) from exc
    try:
        status = os.fstat(fd)
        _require_regular(status, path)
        if status.st_nlink > 1:
            raise KernelError("invalid_path", "A lock file must have a single link.", path=path)
        fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
    except BaseException:
        os.close(fd)
        raise
    return fd


@contextmanager
def lock(root: Path, path: str) -> Iterator[None]:
    """Hold an exclusive lock file. Not reentrant: only the outermost caller may take it."""
    fd = _open_lock(root, path)
    try:
        yield
    finally:
        os.close(fd)


@contextmanager
def task_lock(root: Path, *key: str, wait: bool = True) -> Iterator[bool]:
    """Let only one process at a time do the task with this key. It may take long and blocks nothing else.

    Taken before the project lock. The lock file goes away with the task. Without ``wait`` it gives
    ``False`` at once when somebody else is doing the task.
    """
    path = f"{_TASKS}/{sha256(chr(0).join(key).encode('utf-8')).hexdigest()}"
    while True:
        try:
            fd = _open_lock(root, path, wait=wait)
        except BlockingIOError:
            yield False
            return
        try:
            # Whoever held the lock before has removed the file, so another one may be locked by now.
            current = os.stat(root / path, follow_symlinks=False)
            if (current.st_dev, current.st_ino) == (os.fstat(fd).st_dev, os.fstat(fd).st_ino):
                break
        except FileNotFoundError:
            pass
        except BaseException:
            os.close(fd)
            raise
        os.close(fd)
    try:
        yield True
    finally:
        (root / path).unlink(missing_ok=True)
        os.close(fd)


def project_lock(root: Path) -> ContextManager[None]:
    """Serialize changes to one project. Commands take it; the functions they call do not."""
    return lock(root, PROJECT_LOCK)


def read_yaml(root: Path, path: str) -> dict:
    """Read a YAML mapping below ``root``."""
    return yaml.load(read_text(root, path), source=path)


def checked_path(path: Path, *, directory: bool) -> Path:
    """Check every component of an absolute path without resolving symbolic links."""
    if not path.is_absolute():
        raise KernelError("invalid_path", "Expected an absolute path.", path=str(path))
    current = Path(path.anchor)
    for index, part in enumerate(path.parts[1:], 1):
        if part == "..":
            current = current.parent
            continue
        current = current / part
        is_directory = directory or index < len(path.parts) - 1
        try:
            status = current.lstat()
        except OSError as exc:
            raise _io_error(exc, str(current)) from exc
        except ValueError as exc:
            raise KernelError("invalid_path", "Cannot access path.", path=str(current)) from exc
        valid = stat.S_ISDIR(status.st_mode) if is_directory else stat.S_ISREG(status.st_mode)
        if not valid:
            raise KernelError("invalid_path", "Expected a folder or regular file without symbolic links.",
                              path=str(current))
    if not directory and current == Path(path.anchor):
        raise KernelError("invalid_path", "Expected a regular file.", path=str(current))
    return current
