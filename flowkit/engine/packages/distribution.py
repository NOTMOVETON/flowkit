"""Install immutable per-project snapshots without executing extension code."""

from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory

from ..files import (
    dump_yaml, ensure_dir, list_entries, project_lock, read_bytes, read_yaml, write_text,
)
from ..model import EngineError, Package
from .common import excluded, name, reference, version
from .manifest import schema_for, validate_manifest

_REGISTRY = ".flowkit/engine/packages"


def _identity(manifest: dict) -> str:
    package = name(manifest.get("id"), "package id")
    return f"{package}@{version(manifest.get('version'))}"


def _walk_error(exc: OSError) -> None:
    raise exc


def _paths(directory: Path, *, installed: bool) -> list[str]:
    """Collect deterministic names, rejecting links including directory links."""
    if not stat.S_ISDIR(directory.lstat().st_mode):
        raise EngineError("invalid_path", "Choose a regular package directory.", path=str(directory))
    paths = []
    for current, dirs, files, parent in os.fwalk(directory, onerror=_walk_error):
        for part in dirs[:] + files:
            if excluded(part):
                if installed:
                    raise EngineError("package_integrity", "Unexpected entry in the installed package.", path=part)
                if part in dirs:
                    dirs.remove(part)
                continue
            mode = os.stat(part, dir_fd=parent, follow_symlinks=False).st_mode
            rel = (Path(current) / part).relative_to(directory).as_posix()
            if stat.S_ISDIR(mode):
                continue
            if not stat.S_ISREG(mode):
                raise EngineError("invalid_path", "Only regular files can supply package content.", path=rel)
            paths.append(rel)
    return sorted(paths)


def _digest(directory: Path, *, installed: bool, copy_to: Path | None = None) -> str:
    """Hash framed UTF-8 paths and raw bytes, copying those very bytes when staging."""
    checksum = sha256()
    try:
        for rel in _paths(directory, installed=installed):
            data = read_bytes(directory, rel, reject_hardlinks=installed)
            for raw in (rel.encode("utf-8"), data):
                checksum.update(len(raw).to_bytes(8, "big"))
                checksum.update(raw)
            if copy_to is not None:
                target = copy_to / rel
                target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
    except (OSError, UnicodeError, RecursionError) as exc:
        raise EngineError("invalid_package", "Cannot read or copy the package tree.", path=str(directory)) from exc
    return checksum.hexdigest()


def _validated(directory: Path, digest: str, expected: str | None = None) -> Package:
    # Resolution needs the same file readers as the package loader.
    from ..context import validate_manifest as validate_bindings

    manifest = read_yaml(directory, "extension.yaml")
    ref = _identity(manifest)
    if expected is not None and ref != expected:
        raise EngineError("package_integrity", "Package identity changed.", expected=expected, actual=ref)
    package = Package(ref, directory, manifest, digest)
    validate_manifest(package)
    # Skill resolution below checks that every displayed inline contract is
    # self-contained. Operations and state have no skill route of their own.
    for operation in manifest.get("operations", {}).values():
        for key in ("inputs", "outputs"):
            schema_for(package, operation[key])
    if "state" in manifest:
        schema_for(package, manifest["state"])
    validate_bindings(package)
    return package


def validate_package(source: Path) -> Package:
    """Validate a source directory in isolation, before any project bindings exist."""
    directory = Path(source).absolute()
    return _validated(directory, _digest(directory, installed=False))


def load_package(root: Path, ref: str) -> Package:
    """Check both the identity and the complete payload of an installed release."""
    key, release = reference(ref).split("@")
    root = Path(root).resolve()
    relative = f"{_REGISTRY}/{key}/{release}"
    if release not in list_entries(root, f"{_REGISTRY}/{key}"):
        raise EngineError("package_not_installed", f"Install the exact release {ref} first.", ref=ref)
    if set(list_entries(root, relative)) != {"metadata.yaml", "payload"}:
        raise EngineError("package_integrity", "Incomplete or unexpected package files.", ref=ref)
    record = read_yaml(root, f"{relative}/metadata.yaml")
    directory = root / relative / "payload"
    digest = _digest(directory, installed=True)
    if record != {"ref": ref, "digest": digest}:
        raise EngineError("package_integrity", "Installed files differ from their snapshot.", ref=ref)
    return _validated(directory, digest, ref)


def list_packages(root: Path) -> list[dict]:
    """List only complete, verified releases. Hidden staging folders are private."""
    root = Path(root).resolve()
    packages = []
    for key in list_entries(root, _REGISTRY):
        name(key, "package id")
        for release in list_entries(root, f"{_REGISTRY}/{key}"):
            if release.startswith(".install-"):
                continue
            package = load_package(root, f"{key}@{release}")
            packages.append({"ref": package.ref, "digest": package.digest})
    return packages


def install_package(root: Path, source: Path) -> dict:
    """Publish a validated snapshot atomically. Selection is a separate operation."""
    root = Path(root).resolve()
    source = Path(source).absolute()
    ref = _identity(read_yaml(source, "extension.yaml"))
    key, release = ref.split("@")
    with project_lock(root):
        parent = ensure_dir(root, f"{_REGISTRY}/{key}")
        try:
            with TemporaryDirectory(prefix=".install-", dir=parent) as tmp:
                stage = Path(tmp)
                payload = stage / "payload"
                payload.mkdir(mode=0o700)
                digest = _digest(source, installed=False, copy_to=payload)
                record = {"ref": ref, "digest": digest}
                if release in list_entries(root, f"{_REGISTRY}/{key}"):
                    stored = load_package(root, ref)
                    if stored.digest != digest:
                        raise EngineError(
                            "package_conflict",
                            f"{ref} is already installed with different content. Publish a new version.",
                            ref=ref, installed=stored.digest, candidate=digest,
                        )
                    return {**record, "status": "unchanged"}

                _validated(payload, digest, ref)
                write_text(stage, "metadata.yaml", dump_yaml(record), exclusive=True)
                os.rename(stage, parent / release)
                folder = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                try:
                    os.fsync(folder)
                finally:
                    os.close(folder)
        except OSError as exc:
            raise EngineError("install_failed", f"Cannot publish {ref}.", ref=ref) from exc
    return {**record, "status": "installed"}
