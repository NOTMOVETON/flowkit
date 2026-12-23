"""Local Codex project approvals and thread bindings."""

from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import stat

from flowkit.engine.model import EngineError
from flowkit.engine.services import validate_session


_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS projects ("
    "root TEXT PRIMARY KEY, device INTEGER NOT NULL, inode INTEGER NOT NULL)",
    "CREATE TABLE IF NOT EXISTS bindings ("
    "thread TEXT PRIMARY KEY, root TEXT NOT NULL REFERENCES projects(root) ON DELETE CASCADE)",
)


def _config_directory() -> Path:
    xdg = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    base = xdg if xdg.is_absolute() else Path.home() / ".config"
    if ".." in base.parts or base.resolve() != base:
        raise ValueError(f"Expected a canonical user configuration path: {base}")
    if os.name == "posix":
        for path in (base, *base.parents):
            try:
                status = path.lstat()
            except FileNotFoundError:
                continue
            if status.st_uid not in (0, os.getuid()) or (
                status.st_mode & 0o002 and not status.st_mode & stat.S_ISVTX
            ):
                raise ValueError(f"Untrusted registry ancestor: {path}")
    return base / "flowkit" / "codex"


def _private(path: Path, kind) -> None:
    info = path.lstat()
    if not kind(info.st_mode) or (stat.S_ISREG(info.st_mode) and info.st_nlink != 1):
        raise ValueError(f"Invalid registry path: {path}")
    if os.name == "posix" and (info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise ValueError(f"Registry path must be owner-private: {path}")


@contextmanager
def _database(*, write: bool = False, create: bool = False):
    directory = _config_directory()
    parent = directory.parent
    path = directory / "registry.sqlite3"
    connection = None
    try:
        if create:
            parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            parent_info = parent.lstat()
        except FileNotFoundError as exc:
            if create:
                raise ValueError(f"Registry path disappeared: {parent}") from exc
            yield None
            return
        if not stat.S_ISDIR(parent_info.st_mode):
            raise ValueError(f"Invalid registry path: {parent}")
        if os.name == "posix" and (
            parent_info.st_uid != os.getuid() or parent_info.st_mode & 0o022
        ):
            raise ValueError(f"Registry parent must be controlled by its owner: {parent}")
        if create:
            directory.mkdir(mode=0o700, exist_ok=True)
        try:
            _private(directory, stat.S_ISDIR)
        except FileNotFoundError as exc:
            if create:
                raise ValueError(f"Registry path disappeared: {directory}") from exc
            yield None
            return
        if create:
            try:
                descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                pass
            else:
                os.close(descriptor)
        try:
            _private(path, stat.S_ISREG)
        except FileNotFoundError as exc:
            if create:
                raise ValueError(f"Registry path disappeared: {path}") from exc
            yield None
            return
        for suffix in ("-journal", "-wal", "-shm"):
            try:
                _private(directory / (path.name + suffix), stat.S_ISREG)
            except FileNotFoundError:
                pass
        mode = "rw" if write else "ro"
        connection = sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True)
        connection.execute("PRAGMA trusted_schema = OFF")
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            if write:
                connection.execute("BEGIN IMMEDIATE")
                for statement in _SCHEMA:
                    connection.execute(statement)
            else:
                connection.execute("BEGIN")
                if connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='projects'"
                ).fetchone() is None:
                    # The first activation may still be initializing the database.
                    yield None
                    return
            yield connection
    except (OSError, sqlite3.Error) as exc:
        raise ValueError(f"Cannot access Codex activation registry: {exc}") from exc
    finally:
        if connection is not None:
            connection.close()


def _canonical(path: Path, *, strict: bool = True) -> Path:
    try:
        return path.resolve(strict=strict)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"Cannot resolve project path: {path}") from exc


def _project_identity(root: Path) -> tuple[int, int] | None:
    try:
        if root.resolve(strict=True) != root:
            return None
        directory = root.lstat()
        marker = (root / "flowkit.yaml").lstat()
    except (OSError, RuntimeError):
        return None
    if stat.S_ISDIR(directory.st_mode) and stat.S_ISREG(marker.st_mode) and marker.st_nlink == 1:
        return directory.st_dev, directory.st_ino
    return None


def _approved(connection, root: Path) -> bool:
    if connection is None:
        return False
    identity = _project_identity(root)
    if identity is None:
        return False
    approved = connection.execute(
        "SELECT device, inode FROM projects WHERE root = ?", (str(root),)
    ).fetchone()
    return approved == identity


def valid_thread(thread: object) -> bool:
    try:
        validate_session(thread)
    except EngineError:
        return False
    return True


def activate(path: Path) -> dict:
    """Approve the canonical project root and its current directory identity."""
    root = _canonical(path)
    if _config_directory().is_relative_to(root):
        raise ValueError("Keep the activation registry outside the project.")
    identity = _project_identity(root)
    if identity is None:
        raise ValueError(f"Project root must contain a regular flowkit.yaml: {root}")
    with _database(write=True, create=True) as connection:
        if _project_identity(root) != identity:
            raise ValueError(f"Project root changed during activation: {root}")
        if not _approved(connection, root):
            # Deleting an earlier approval also revokes all its thread bindings.
            connection.execute("DELETE FROM projects WHERE root = ?", (str(root),))
            connection.execute("INSERT INTO projects VALUES (?, ?, ?)", (str(root), *identity))
    return {"ok": True, "project": str(root)}


def deactivate(path: Path) -> dict:
    """Revoke approval and associated threads, even for a missing root."""
    root = _canonical(path, strict=False)
    with _database(write=True) as connection:
        if connection is not None:
            connection.execute("DELETE FROM projects WHERE root = ?", (str(root),))
    return {"ok": True, "project": str(root)}


def status() -> dict:
    """List the canonical roots whose approvals are still valid."""
    with _database() as connection:
        projects = []
        if connection is not None:
            for (root,) in connection.execute("SELECT root FROM projects ORDER BY root"):
                if _approved(connection, Path(root)):
                    projects.append(root)
    return {"ok": True, "projects": projects}


def resolve(path: Path) -> Path | None:
    """Discover the nearest project and require its exact root to be approved."""
    from flowkit.engine.api import discover

    try:
        root = discover(path) if path.is_dir() else None
    except (OSError, ValueError, EngineError):
        return None
    if root is None:
        return None
    with _database() as connection:
        return root if _approved(connection, root) else None


def bind(thread: str, root: Path | None, *, replace: bool = True) -> None:
    """Associate the acting thread with an approved root, or clear the binding."""
    if not valid_thread(thread):
        raise ValueError("Invalid thread identity")
    with _database(write=True) as connection:
        if root is None:
            if connection is not None:
                connection.execute("DELETE FROM bindings WHERE thread = ?", (thread,))
            return
        canonical = _canonical(root)
        if not _approved(connection, canonical):
            raise ValueError(f"Project is not active: {canonical}")
        if not replace:
            existing = connection.execute(
                "SELECT root FROM bindings WHERE thread = ?", (thread,)
            ).fetchone()
            if existing is not None and existing[0] != str(canonical):
                if _approved(connection, Path(existing[0])):
                    raise ValueError("Thread is already bound to another project")
        connection.execute(
            "INSERT INTO bindings VALUES (?, ?) ON CONFLICT(thread) DO UPDATE SET root=excluded.root",
            (thread, str(canonical)),
        )


def lookup(thread: str) -> Path | None:
    """Read a thread's binding and recheck its root approval."""
    if not valid_thread(thread):
        raise ValueError("Invalid thread identity")
    with _database() as connection:
        if connection is None:
            return None
        binding = connection.execute(
            "SELECT root FROM bindings WHERE thread = ?", (thread,)
        ).fetchone()
        if binding is None:
            return None
        root = Path(binding[0])
        return root if _approved(connection, root) else None
