"""Owner-relative POSIX path handling and confined UTF-8 input files."""
from __future__ import annotations

import errno
import os
from pathlib import Path, PurePosixPath
import stat

from .errors import FlowError


def local_path(value: str) -> PurePosixPath:
    if (not isinstance(value, str) or not value or '\\' in value
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise FlowError('invalid_path', f'Invalid owner-relative path {value!r}', path=value)
    path = PurePosixPath(value)
    if path.is_absolute() or '..' in path.parts or not path.parts:
        raise FlowError('invalid_path', f'Path must stay within its owner: {value!r}', path=value)
    return path


def read_file(root: str | Path, relative: str) -> bytes:
    parts = local_path(relative).parts
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for component in parts[:-1]:
            child = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = child
        descriptor = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(descriptor, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise FlowError('invalid_path', f'Expected a regular file: {relative}', path=relative)
            return stream.read()
    except OSError as exc:
        if exc.errno in {errno.ELOOP, errno.ENOTDIR}:
            raise FlowError('invalid_path', f'Path component is a symlink or has the wrong kind: {relative}',
                            root=os.fspath(root), path=relative) from exc
        raise
    finally:
        os.close(directory)


def utf8(raw: bytes, source: str) -> str:
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise FlowError('invalid_utf8', f'Source is not UTF-8: {source}', source=source) from exc
