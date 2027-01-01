"""What a person allowed on this machine. One private file per approval, outside any project."""

from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path
import shlex
import stat
from typing import Any, Mapping, Sequence

from ..errors import KernelError
from ..io import yaml
from ..io.files import checked_path, read_yaml, write_text
from .model import Extension


def _identity(folder: Path) -> dict[str, object]:
    """Identify a folder so that another one put at the same path needs its own approval.

    A file is identified by its path alone, because editors replace a file when they save it.
    """
    try:
        status = folder.lstat()
    except OSError as exc:
        raise KernelError("missing_file", f"The approved folder {folder} is gone.", path=str(folder)) from exc
    if stat.S_ISREG(status.st_mode):
        return {"path": str(folder), "file": True}
    if not stat.S_ISDIR(status.st_mode):
        raise KernelError("invalid_path", "Expected a folder or a regular file.", path=str(folder))
    return {"path": str(folder), "device": status.st_dev, "inode": status.st_ino}


def allow_path_command(root: Path, path: Path, *, directory: bool = True) -> str:
    """Return a command that approves an outside ``path``, or else the nearest existing folder above it.

    A folder that holds the project itself would allow too much, so then the missing folder or file is created.
    """
    existing = next(item for item in (path, *path.parents) if item.exists())
    if root.is_relative_to(existing):
        folder, file = path if directory else path.parent, shlex.quote(str(path))
        steps = [f"mkdir -p {shlex.quote(str(folder))}"] if folder != existing else []
        steps += [] if directory else [f"touch {file}"]
        return " && ".join([*steps, f"flowkit allow-path {file}"])
    return f"flowkit allow-path {shlex.quote(str(existing))}"


def approval_command(extension: Extension) -> str:
    """Return the command with which a person approves the code of an extension."""
    working = f"--path {shlex.quote(str(extension.root))}" if extension.origin == "working" else extension.ref
    return f"flowkit approve {working}"


def code_origin(extension: Extension) -> dict[str, Any]:
    """Tell apart whose code an extension id stands for: the installed one, or that of one working folder."""
    return {"extension": extension.id,
            **({"folder": _identity(extension.root)} if extension.origin == "working" else {})}


class Approvals:
    """Approved projects, extension code, secrets for it and external paths of one user.

    ``private`` are FlowKit's own folders: no project may use them, whatever was approved.
    """

    def __init__(self, directory: Path, private: Sequence[Path] = ()) -> None:
        self.directory = directory
        self._private = tuple(Path(os.path.realpath(folder)) for folder in private)

    # Storage

    def _checked_directory(self, *, create: bool) -> Path | None:
        current = Path(self.directory.anchor)
        for part in self.directory.parts[1:]:
            current = current / part
            try:
                if create:
                    current.mkdir(mode=0o700, exist_ok=True)
                status = current.lstat()
            except FileNotFoundError:
                return None
            except (OSError, ValueError) as exc:
                raise KernelError("invalid_approvals", "Cannot access approvals.", path=str(current)) from exc
            if not stat.S_ISDIR(status.st_mode):
                raise KernelError("invalid_approvals", "The approvals path must not contain symbolic links.",
                                  path=str(current))
            if current == self.directory and (status.st_uid != os.getuid() or status.st_mode & 0o077):
                raise KernelError("invalid_approvals", "Approvals must be private to the user.", path=str(current))
            if status.st_uid not in (0, os.getuid()) or (
                    status.st_mode & 0o002 and not status.st_mode & stat.S_ISVTX):
                raise KernelError("invalid_approvals", "Other users can modify the approvals path.",
                                  path=str(current))
        return self.directory

    @staticmethod
    def _file(kind: str, *key: str) -> str:
        return f"{kind}-{sha256(chr(0).join((kind, *key)).encode('utf-8')).hexdigest()}.yaml"

    def _read(self, file: str) -> dict | None:
        directory = self._checked_directory(create=False)
        if directory is None:
            return None
        path = directory / file
        try:
            status = path.lstat()
        except FileNotFoundError:
            return None
        if (not stat.S_ISREG(status.st_mode) or status.st_nlink != 1 or status.st_uid != os.getuid()
                or status.st_mode & 0o022):
            raise KernelError("invalid_approvals", "An approval must be a private file of the user.", path=str(path))
        return read_yaml(directory, file)

    def _grant(self, file: str, value: dict) -> None:
        directory = self._checked_directory(create=True)
        assert directory is not None
        self._read(file)
        write_text(directory, file, yaml.dump(value))

    def _revoke(self, file: str) -> bool:
        try:
            if self._read(file) is None:
                return False
        except KernelError as exc:
            if exc.code not in ("invalid_yaml", "invalid_utf8"):
                raise
            # A damaged record allows nothing, and only removing it makes room for another.
        (self.directory / file).unlink()
        return True

    def _outside(self, root: Path) -> None:
        if self.directory.is_relative_to(root):
            raise KernelError("invalid_approvals", "Approvals must be stored outside the project.",
                              path=str(self.directory))

    # Projects

    def allow_project(self, root: Path) -> None:
        """Allow delivering the texts of the project at ``root`` to agents."""
        self._outside(root)
        self._grant(self._file("project", str(root)), {"project": _identity(root)})

    def revoke_project(self, root: Path) -> bool:
        """Forget the project; return whether it was approved."""
        return self._revoke(self._file("project", str(root)))

    def project_allowed(self, root: Path) -> bool:
        """Tell whether this very folder was approved."""
        self._outside(root)
        return self._read(self._file("project", str(root))) == {"project": _identity(root)}

    # Extension code

    def approve_code(self, extension: Extension) -> None:
        """Allow running the code of these exact installed files."""
        self._grant(self._file("code", extension.ref), {"extension": extension.ref, "digest": extension.digest})

    def revoke_code(self, ref: str) -> bool:
        """Forget the approval of an installed version."""
        return self._revoke(self._file("code", ref))

    def approve_folder(self, folder: Path) -> None:
        """Allow a working folder: reading it from any project and running its code."""
        self._grant(self._file("folder", str(folder)), {"folder": _identity(checked_path(folder, directory=True))})

    def revoke_folder(self, folder: Path) -> bool:
        """Forget the approval of a working folder."""
        return self._revoke(self._file("folder", str(folder)))

    def folder_approved(self, folder: Path) -> bool:
        """Tell whether this very working folder was approved."""
        record = self._read(self._file("folder", str(folder)))
        return record is not None and record == {"folder": _identity(folder)}

    def refuse_folder_approval_overlap(self, folder: Path) -> None:
        """Keep new copies disjoint from present and formerly approved folders."""
        directory = self._checked_directory(create=False)
        if directory is None:
            return
        for file in directory.glob("folder-*.yaml"):
            record = self._read(file.name) or {}
            identity = record.get("folder")
            if not isinstance(identity, dict) or not isinstance(identity.get("path"), str):
                raise KernelError("invalid_approvals", "Repair the working folder approval.", path=str(file))
            approved = Path(identity["path"])
            if folder.is_relative_to(approved) or approved.is_relative_to(folder):
                raise KernelError("invalid_path", "Choose a new folder separate from any approved working folder.",
                                  path=str(folder), approved=str(approved))

    def code_approved(self, extension: Extension) -> bool:
        """Tell whether the operations and programs of the extension may run."""
        if extension.origin == "bundled" or not extension.has_code:
            return True
        if extension.origin == "working":
            return self.folder_approved(extension.root)
        return self._read(self._file("code", extension.ref)) == {
            "extension": extension.ref, "digest": extension.digest}

    def require_code(self, extension: Extension) -> None:
        """Refuse to run anything of an extension whose code a person has not approved."""
        if not self.code_approved(extension):
            command = approval_command(extension)
            raise KernelError("code_not_approved", f"The code of {extension.ref} is not approved on this machine. A "
                              f"person must review it and run: {command}", extension=extension.ref, command=command)

    # Programs that a service manager may start without a person

    def allow_service(self, root: Path, instance: str, address: str, program: str, extension: Extension) -> None:
        """Let a program of an instance, given by its folder, be started without a person at a terminal.

        The folder and the address of now are noted for :meth:`services`, and decide nothing.
        """
        self._outside(root)
        self._grant(self._file("service", str(root), instance, program),
                    {**self._service(root, program, extension), "instance": instance, "address": address})

    def revoke_service(self, root: Path, instance: str, program: str) -> bool:
        """Forget that a program may be started without a person; return whether it was allowed."""
        return self._revoke(self._file("service", str(root), instance, program))

    def service_allowed(self, root: Path, instance: str, program: str, extension: Extension) -> bool:
        """Tell whether a person let this program of this very project folder start by itself."""
        self._outside(root)
        record = self._read(self._file("service", str(root), instance, program)) or {}
        return {key: value for key, value in record.items() if key not in ("instance", "address")} == self._service(
            root, program, extension)

    def services(self, root: Path) -> list[Mapping[str, str]]:
        """List what may start by itself in this very project folder: ``program`` with the folder ``instance`` and
        the ``address`` that its instance had then."""
        directory, found = self._checked_directory(create=False), []
        for file in sorted(directory.glob("service-*.yaml")) if directory is not None else ():
            try:
                record = self._read(file.name) or {}
            except KernelError:
                continue  # A damaged record allows nothing.
            noted = {key: record[key] for key in ("instance", "address", "program")
                     if isinstance(record.get(key), str)}
            if record.get("project") == _identity(root) and len(noted) == 3:
                found.append(noted)
        return found

    @staticmethod
    def _service(root: Path, program: str, extension: Extension) -> dict[str, Any]:
        return {"project": _identity(root), "program": program, **code_origin(extension)}

    # Secrets for the code of an extension

    def allow_secret(self, root: Path, instance: str, need: str, terms: Mapping[str, Any]) -> None:
        """Let an instance, given by its folder, use a secret for one need as long as the terms stay the same."""
        self._outside(root)
        self._grant(self._file("secret", str(root), instance, need),
                    {"project": _identity(root), "instance": instance, "need": need, "terms": dict(terms)})

    def revoke_secret(self, root: Path, instance: str, need: str) -> bool:
        """Forget what was allowed for a need; return whether there was anything."""
        return self._revoke(self._file("secret", str(root), instance, need))

    def secret_terms(self, root: Path, instance: str, need: str) -> Mapping[str, Any] | None:
        """Return the terms a person agreed to for this very project folder, if any."""
        self._outside(root)
        record = self._read(self._file("secret", str(root), instance, need))
        return record["terms"] if record is not None and record.get("project") == _identity(root) else None

    # Paths outside a project

    def refuse_private(self, path: Path) -> None:
        """Refuse a path in FlowKit's own folders."""
        if any(path.is_relative_to(folder) for folder in self._private):
            raise KernelError("invalid_path", f"{path} belongs to FlowKit itself.", path=str(path))

    def allow_path(self, root: Path, path: Path) -> None:
        """Allow the project at ``root`` to use a folder with its content, or a single file, outside it."""
        self._outside(root)
        self.refuse_private(path)
        self._grant(self._file("path", str(root), str(path)),
                    {"project": _identity(root), "folder": _identity(checked_path(path, directory=path.is_dir()))})

    def revoke_path(self, root: Path, path: Path) -> bool:
        """Forget an approved outside folder or file."""
        return self._revoke(self._file("path", str(root), str(path)))

    def path_allowed(self, root: Path, path: Path) -> bool:
        """Tell whether ``path`` is approved for the project or lies in an approved folder."""
        self._outside(root)
        for folder in (path, *path.parents):
            record = self._read(self._file("path", str(root), str(folder)))
            if record is not None and record == {"project": _identity(root), "folder": _identity(folder)}:
                return True
        return False
