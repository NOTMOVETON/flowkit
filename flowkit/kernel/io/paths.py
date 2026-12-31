"""Owner-relative path syntax, per-user folders and project discovery."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path, PurePosixPath
import stat
from typing import Mapping

from ..errors import KernelError

PROJECT_FILE = "flowkit.yaml"
# Secrets of a project lie in such a folder at its root; the notes and texts of FlowKit never come from one.
SECRETS_FOLDER = ".secrets"
# Never part of an instance, whatever a configuration says.
PRIVATE_FOLDERS = frozenset({".git", ".flowkit", SECRETS_FOLDER})


def relative_path(value: object, label: str = "path") -> str:
    """Normalize a ``/``-separated path that must stay inside its owner; ``.`` is the owner."""
    if (not isinstance(value, str) or not value or "\\" in value
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise KernelError("invalid_path", f"Invalid {label}: {value!r}.", path=value)
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts:
        raise KernelError("invalid_path", f"The {label} must stay inside its owner: {value!r}.", path=value)
    return path.as_posix()


def secret_name(value: object, label: str = "name of a secret") -> str:
    """Require the name of a secret: the normalized path of its file inside a store."""
    if relative_path(value, label) != value or value == ".":
        raise KernelError("invalid_path", f"Write the {label} as a plain relative path such as api-key or "
                          f"service/key.json, not {value!r}.", path=value)
    return value  # type: ignore[return-value]


def among_secrets(root: Path, path: Path) -> bool:
    """Tell whether an absolute path lies in a folder for secrets, of the project at ``root`` or of another one."""
    inner = path.relative_to(root) if path.is_relative_to(root) else path
    return SECRETS_FOLDER in inner.parts


def join(base: str, name: str) -> str:
    """Join normalized relative paths, treating ``.`` as the empty prefix."""
    return name if base == "." else base if name == "." else f"{base}/{name}"


def contains(outer: str, inner: str) -> bool:
    """Tell whether a normalized relative path is ``outer`` itself or lies below it."""
    return outer == "." or inner == outer or inner.startswith(outer + "/")


def within(outer: str, path: str) -> str:
    """Write a normalized path relative to the folder ``outer`` that contains it."""
    return path if outer == "." else path[len(outer) + 1:]


def anchored(root: Path, path: Path) -> tuple[Path, str]:
    """Split an absolute path into a base and a relative path; the base is ``root`` when possible.

    Places approved outside the project start at the file system root, so that every ancestor is
    opened without following links.
    """
    base = root if path.is_relative_to(root) else Path(path.anchor)
    return base, path.relative_to(base).as_posix()


@dataclass(frozen=True)
class UserPaths:
    """FlowKit's own folders for configuration, data and cache of one user."""

    config: Path
    data: Path
    cache: Path

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] | None = None) -> UserPaths:
        """Use ``FLOWKIT_HOME`` when set, otherwise the XDG base directories."""
        env = os.environ if environ is None else environ
        if env.get("FLOWKIT_HOME"):
            home = Path(env["FLOWKIT_HOME"])
            roots = [home / "config", home / "data", home / "cache"]
        else:
            roots = [
                (Path(env[key]) if env.get(key) else Path.home() / default) / "flowkit"
                for key, default in (("XDG_CONFIG_HOME", ".config"), ("XDG_DATA_HOME", ".local/share"),
                                     ("XDG_CACHE_HOME", ".cache"))
            ]
        for root in roots:
            if not root.is_absolute() or ".." in root.parts:
                raise KernelError("invalid_path", "User folders must be absolute and canonical.", path=str(root))
        return cls(*roots)

    @property
    def config_file(self) -> Path:
        """User settings."""
        return self.config / "config.yaml"

    @property
    def approvals(self) -> Path:
        """Private approval records."""
        return self.config / "approvals"

    @property
    def secrets(self) -> Path:
        """Secrets of the user, for all projects."""
        return self.config / "secrets"

    @property
    def extensions(self) -> Path:
        """Installed extensions and their index."""
        return self.data / "extensions"

    @property
    def models(self) -> Path:
        """Downloaded local search models."""
        return self.cache / "models"


def real_path(base: Path, path: str | Path) -> Path:
    """Return the absolute path that ``path``, written in the folder ``base``, leads to through all links.

    What is checked and used afterwards is this path, so a link never leads out of an approved place.
    """
    try:
        return Path(os.path.realpath(os.path.abspath(base / path)))
    except (OSError, ValueError) as exc:
        raise KernelError("invalid_path", "Cannot access path.", path=str(path)) from exc


def discover(start: Path) -> Path | None:
    """Return the nearest folder with ``flowkit.yaml``, never skipping an invalid inner one."""
    try:
        here = Path(start).resolve(strict=True)
        for folder in (here, *here.parents):
            try:
                marker = (folder / PROJECT_FILE).lstat()
            except (FileNotFoundError, NotADirectoryError):
                continue
            if not stat.S_ISREG(marker.st_mode) or marker.st_nlink != 1:
                raise KernelError("invalid_project", "flowkit.yaml must be a regular, unlinked file.",
                                  path=str(folder / PROJECT_FILE))
            return folder
    except (OSError, RuntimeError, ValueError) as exc:
        raise KernelError("invalid_path", "Cannot look for a project here.", path=str(start)) from exc
    return None
