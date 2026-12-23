"""User-owned approvals for executable packages and external instruction files."""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path

from ..files import dump_yaml, read_text, read_yaml, write_text
from ..model import EngineError, Package, Project
from .common import reference, string
from .distribution import load_package


def _project_root(root: Path) -> Path:
    try:
        canonical = Path(root).resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as exc:
        raise EngineError("invalid_path", "Cannot resolve project root", path=str(root)) from exc
    if not canonical.is_dir():
        raise EngineError("invalid_path", "Project root must be a directory", path=str(root))
    return canonical


def _checked_path(path: Path, *, directory: bool) -> Path:
    """Check every traversed component without resolving symbolic links."""
    if not path.is_absolute():
        raise EngineError("invalid_path", "Expected an absolute path", path=str(path))
    current = Path(path.anchor)
    for index, part in enumerate(path.parts[1:], 1):
        if part == "..":
            current = current.parent
            continue
        current = current / part
        is_directory = directory or index < len(path.parts) - 1
        try:
            status = current.lstat()
        except FileNotFoundError as exc:
            raise EngineError("missing_file", "Missing file or directory", path=str(current)) from exc
        except (OSError, ValueError) as exc:
            raise EngineError("invalid_path", "Cannot access path", path=str(current)) from exc
        valid = stat.S_ISDIR(status.st_mode) if is_directory else stat.S_ISREG(status.st_mode)
        if not valid:
            raise EngineError("invalid_path", "Expected a directory or regular file without symbolic links", path=str(current))
    if not directory and current == Path(path.anchor):
        raise EngineError("invalid_path", "Expected a regular file", path=str(current))
    return current


def _grant_directory(root: Path, *, create: bool = False) -> Path | None:
    config = os.environ.get("XDG_CONFIG_HOME")
    base = Path(config) if config else Path.home() / ".config"
    if not base.is_absolute() or base.anchor != os.sep or ".." in base.parts:
        raise EngineError("invalid_grant_store", "User configuration path must be absolute and canonical")
    directory = base / "flowkit" / "grants"
    if directory.is_relative_to(root):
        raise EngineError("invalid_grant_store", "Grant storage must be outside the project", path=str(directory))

    # Even absent grant stores must reject any existing symbolic-link ancestors.
    current = Path(directory.anchor)
    for part in directory.parts[1:]:
        current = current / part
        try:
            if create:
                current.mkdir(mode=0o700, exist_ok=True)
            status = current.lstat()
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as exc:
            raise EngineError("invalid_grant_store", "Cannot access user grant storage", path=str(current)) from exc
        if not stat.S_ISDIR(status.st_mode):
            raise EngineError("invalid_grant_store", "Grant storage path must consist of directories without symbolic links", path=str(current))
        if current == directory and (status.st_uid != os.getuid() or status.st_mode & 0o077):
            raise EngineError("invalid_grant_store", "Grant storage must be private to the current user", path=str(current))
        if status.st_uid not in (0, os.getuid()) or (
            status.st_mode & 0o002 and not status.st_mode & stat.S_ISVTX
        ):
            raise EngineError("invalid_grant_store", "Grant storage ancestor can be modified by other users", path=str(current))
    return directory


def _grant_name(root: Path, kind: str, target: str) -> str:
    key = f"{root}\0{kind}\0{target}".encode("utf-8")
    return f"{kind}-{hashlib.sha256(key).hexdigest()}.yaml"


def _identity(directory: Path) -> dict:
    """A fresh checkout at a previously approved path needs its own review."""
    status = directory.lstat()
    if not stat.S_ISDIR(status.st_mode):
        raise EngineError("invalid_path", "Expected an approved directory.", path=str(directory))
    return {"path": str(directory), "device": status.st_dev, "inode": status.st_ino}


def _read_grant(root: Path, kind: str, target: str) -> dict | None:
    directory = _grant_directory(root)
    if directory is None:
        return None
    name = _grant_name(root, kind, target)
    path = directory / name
    try:
        status = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise EngineError("invalid_grant_store", "Cannot access grant", path=str(path)) from exc
    if (not stat.S_ISREG(status.st_mode) or status.st_nlink != 1
            or status.st_uid != os.getuid() or status.st_mode & 0o022):
        raise EngineError("invalid_grant_store", "Grant must be an unshared user-owned file", path=str(path))
    return read_yaml(directory, name)


def _set_grant(root: Path, kind: str, target: str, value: dict | None) -> None:
    # Separate records make updates to unrelated grants independent.
    directory = _grant_directory(root, create=value is not None)
    if directory is None:
        return
    name = _grant_name(root, kind, target)
    _read_grant(root, kind, target)
    if value is not None:
        write_text(directory, name, dump_yaml(value))
    else:
        try:
            (directory / name).unlink(missing_ok=True)
        except OSError as exc:
            raise EngineError("invalid_grant_store", "Cannot revoke grant", path=str(directory / name)) from exc


def trust_package(root: Path, ref: str, digest: str, *, revoke: bool = False) -> dict:
    """Approve the exact installed bytes at one project root."""
    if revoke:
        return revoke_package(root, ref)
    root = _project_root(root)
    ref = reference(ref)
    digest = string(digest, "digest")
    package = load_package(root, ref)
    if package.digest != digest:
        raise EngineError("digest_mismatch", "Installed package digest does not match approval", ref=ref, digest=package.digest)
    _set_grant(root, "package", ref, {"root": _identity(root), "ref": ref, "digest": digest})
    return {"ref": ref, "digest": digest, "trusted": True}


def revoke_package(root: Path, ref: str) -> dict:
    root = _project_root(root)
    ref = reference(ref)
    grant = _read_grant(root, "package", ref)
    _set_grant(root, "package", ref, None)
    return {"ref": ref, "digest": grant.get("digest") if grant else None, "trusted": False}


def require_trust(root: Path, package: Package) -> None:
    """Revalidate the snapshot before authorizing package execution."""
    root = _project_root(root)
    installed = load_package(root, package.ref)
    if installed != package:
        raise EngineError("digest_mismatch", "Package no longer matches the installed snapshot", ref=package.ref)
    expected = {"root": _identity(root), "ref": package.ref, "digest": package.digest}
    if _read_grant(root, "package", package.ref) != expected:
        raise EngineError("untrusted_package", "Package execution requires approval", ref=package.ref, digest=package.digest)


def allow_external(root: Path, directory: Path, *, revoke: bool = False) -> dict:
    """Approve a directory for declared external instruction and description files."""
    root = _project_root(root)
    directory = Path(directory)
    if not directory.is_absolute():
        directory = root / directory
    if revoke:
        directory = Path(os.path.abspath(directory))
    else:
        directory = _checked_path(directory, directory=True)
    record = None if revoke else {"root": _identity(root), "directory": _identity(directory)}
    _set_grant(root, "external", str(directory), record)
    return {"directory": str(directory), "allowed": not revoke}


def read_project(project: Project, rel: str, *, external: bool = False) -> str:
    """Read local content or an explicitly declared and approved external file."""
    if not external:
        return read_text(project.root, rel, reject_hardlinks=True)
    rel = string(rel, "project path")
    root = _project_root(project.root)
    requested = root / rel
    file = Path(os.path.abspath(requested))
    if file.is_relative_to(root):
        if requested != file:
            _checked_path(requested, directory=False)
        return read_text(root, file.relative_to(root).as_posix(), reject_hardlinks=True)

    declared = any(
        rel == instance.config.get("project", {}).get(field)
        for instance in project.instances.values()
        for field in ("description", "instructions")
    )
    if not declared:
        raise EngineError("external_path_denied", "External file must be a declared project description or instructions", path=rel)
    for directory in file.parents:
        grant = _read_grant(root, "external", str(directory))
        if grant is not None:
            _checked_path(requested, directory=False)
            if grant != {"root": _identity(root), "directory": _identity(directory)}:
                continue
            # Start at the filesystem anchor so the reader checks every ancestor,
            # including the granted directory's own path.
            anchor = Path(file.anchor)
            return read_text(anchor, file.relative_to(anchor).as_posix(), reject_hardlinks=True)
    raise EngineError("external_path_denied", "External file requires a directory approval for this project", path=rel)
