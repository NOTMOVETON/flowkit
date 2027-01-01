"""The per-user store of installed extensions."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from functools import partial
from hashlib import sha256
import os
from pathlib import Path
import shutil
import stat
from tempfile import TemporaryDirectory
from typing import Any, Callable, Iterator, Literal

from ..errors import KernelError
from ..fields import boolean, fields, mapping, split_ref, string, version_key
from ..io import yaml
from ..io.files import checked_path, ensure_dir, lock, read_bytes, read_text, write_text
from ..io.paths import PROJECT_FILE
from .checks import load_extension
from .model import CORE_ID, Extension, excluded
from .sources import Sources, load_source_yaml, refuse_private_source, without_password
from .state_parts import Forms

_INDEX = "index.yaml"
_LOCK = ".lock"
InstallStatus = Literal["installed", "unchanged", "restored"]
# Decides about an extension and its source before anything is installed.
Agree = Callable[[Extension, str], None]


def _raise(exc: OSError) -> None:
    raise exc


def _paths(folder: Path, *, installed: bool) -> list[str]:
    """List payload files in a stable order. Links and special files are rejected."""
    if not stat.S_ISDIR(folder.lstat().st_mode):
        raise KernelError("invalid_path", "Choose a regular extension folder.", path=str(folder))
    paths = []
    for current, dirs, files, parent in os.fwalk(folder, onerror=_raise):
        for part in dirs[:] + files:
            if excluded(part):
                if installed:
                    raise KernelError("extension_integrity", "Unexpected entry in an installed extension.",
                                      path=str(Path(current) / part))
                if part in dirs:
                    dirs.remove(part)
                continue
            mode = os.stat(part, dir_fd=parent, follow_symlinks=False).st_mode
            relative = (Path(current) / part).relative_to(folder).as_posix()
            if stat.S_ISDIR(mode):
                continue
            if not stat.S_ISREG(mode):
                raise KernelError("invalid_path", "Only regular files can belong to an extension.", path=relative)
            paths.append(relative)
    return sorted(paths)


def folder_digest(folder: Path, *, installed: bool = False, copy_to: Path | None = None) -> str:
    """Hash framed UTF-8 paths and raw bytes, optionally copying those very bytes."""
    checksum = sha256()
    try:
        for relative in _paths(folder, installed=installed):
            data = read_bytes(folder, relative, reject_hardlinks=installed)
            for raw in (relative.encode("utf-8"), data):
                checksum.update(len(raw).to_bytes(8, "big"))
                checksum.update(raw)
            if copy_to is not None:
                target = copy_to / relative
                target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
    except (OSError, UnicodeError, RecursionError) as exc:
        raise KernelError("invalid_extension", "Cannot read or copy the extension folder.", path=str(folder)) from exc
    return checksum.hexdigest()


@dataclass(frozen=True)
class Installed:
    """An index record: where an installed version came from and what was copied.

    ``relative`` marks a local folder that was named relative to where the person was.
    """

    ref: str
    source: str
    digest: str
    installed: str
    relative: bool = False


class ExtensionStore:
    """Installed extension versions of one user. ``forms`` are the known kinds of state parts."""

    def __init__(self, directory: Path, core: Extension, shipped: Path, forms: Forms) -> None:
        self.directory = directory
        self.core = core
        self._shipped = shipped
        self._read = partial(load_extension, core=core, forms=forms)

    def bundled(self) -> list[Extension]:
        """Return the extensions that come with FlowKit, without Core. They have to be installed like others."""
        folders = sorted(path.parent for path in self._shipped.glob("*/extension.yaml") if path.parent.name != CORE_ID)
        return [self._read(folder, "bundled") for folder in folders]

    def not_installed(self, ref: str, **details: Any) -> KernelError:
        """Build the error for a missing extension, with the command that installs it."""
        identifier = split_ref(ref)[0]
        shipped = (self._shipped / identifier / "extension.yaml").is_file()
        command = f"flowkit install bundled:{identifier}" if shipped else "flowkit install <source>"
        where = "" if shipped else ", where the source is its folder or git+<url>"
        return KernelError("extension_not_installed", f"{ref} is not installed. A person can run: {command}{where}.",
                           extension=ref, command=command, **details)

    def index(self) -> dict[str, Installed]:
        """Read all records, ordered by id and version."""
        try:
            text = read_text(self.directory, _INDEX)
        except KernelError as exc:
            if exc.code == "missing_file":
                return {}
            raise
        data = fields(load_source_yaml(text, _INDEX), ("format", "extensions"), _INDEX, required=("format",))
        if data["format"] != 1:
            raise KernelError("extension_integrity", "Unknown format of the extension index.")
        records = {}
        for ref, node in mapping(data.get("extensions"), _INDEX).items():
            keys = ("source", "digest", "installed")
            fields(mapping(node, ref), (*keys, "relative"), f"{_INDEX} {ref}", required=keys)
            if split_ref(ref)[1] is None:
                raise KernelError("extension_integrity", f"Invalid reference {ref!r} in the extension index.")
            source, digest, installed = (string(node[key], f"{_INDEX} {ref} {key}") for key in keys)
            records[ref] = Installed(ref, without_password(source), digest, installed,
                                     relative=boolean(node.get("relative", False), f"{_INDEX} {ref} relative"))
        return dict(sorted(records.items(), key=lambda item: _order(item[0])))

    def _write_index(self, records: dict[str, Installed]) -> None:
        extensions = {ref: {"source": item.source, "digest": item.digest, "installed": item.installed,
                            **({"relative": True} if item.relative else {})}
                      for ref, item in sorted(records.items(), key=lambda item: _order(item[0]))}
        write_text(self.directory, _INDEX, yaml.dump({"format": 1, "extensions": extensions}))

    def _folder(self, ref: str) -> Path:
        identifier, release = split_ref(ref)
        return self.directory / identifier / str(release)

    @contextmanager
    def _locked(self) -> Iterator[None]:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with lock(self.directory, _LOCK):
            yield

    def resolve(self, ref: str) -> str:
        """Turn ``id`` or ``id@version`` into the installed ``id@version`` it means."""
        identifier, release = split_ref(ref)
        versions = [item for item in self.index() if split_ref(item)[0] == identifier]
        if release is None and len(versions) > 1:
            raise KernelError("version_required", f"Several versions of {identifier} are installed. Choose one.",
                              installed=versions)
        selected = ref if release else versions[0] if versions else None
        if selected not in versions:
            raise self.not_installed(ref, installed=versions)
        return selected

    def latest(self, identifier: str) -> str:
        """Return the newest installed ``id@version`` of an extension."""
        versions = [item for item in self.index() if split_ref(item)[0] == identifier]
        if not versions:
            raise self.not_installed(identifier, installed=[])
        return versions[-1]

    def load(self, ref: str) -> Extension:
        """Load an installed version from its files as they are now."""
        record = self.index().get(ref)
        if record is None:
            raise self.not_installed(ref)
        folder = self._folder(ref)
        digest = folder_digest(folder, installed=True)
        extension = self._read(folder, "installed", digest=digest, modified=digest != record.digest)
        if extension.ref != ref:
            raise KernelError("extension_integrity", f"The folder of {ref} now contains {extension.ref}.",
                              extension=ref)
        return extension

    def copy_installed(self, ref: str, stage: Path) -> Installed:
        """Copy the bytes of an installed version and verify them against its index record."""
        record = self.index().get(ref)
        if record is None:
            raise self.not_installed(ref)
        folder = checked_path(self._folder(ref), directory=True)
        if folder_digest(folder, installed=True, copy_to=stage) != record.digest:
            raise KernelError("extension_integrity", f"The files of {ref} changed after installation. Restore "
                              "the installed version and try again.", extension=ref)
        return record

    def read_folder(self, folder: Path) -> Extension:
        """Check a working folder, which may be that of Core, and return what it holds."""
        return self._read(folder, "working")

    def load_folder(self, folder: Path) -> Extension:
        """Load a working folder directly, without copying it or fixing its version."""
        extension = self.read_folder(folder)
        if extension.id == CORE_ID:
            raise KernelError("reserved_id", "The id core belongs to the bundled Core.", path=str(folder))
        return extension

    @contextmanager
    def stage(self, folder: Path, source: str, *, expected: str | None = None,
              digest: str | None = None, preview: bool = False) -> Iterator[Extension]:
        """Check an isolated copy. For previews leave even the store directory untouched."""
        refuse_private_source(source)
        if not preview:
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".install-", dir=None if preview else self.directory) as temporary:
            stage = Path(temporary) / "payload"
            stage.mkdir(mode=0o700)
            extension = self._read(stage, "installed", digest=folder_digest(folder, copy_to=stage))
            ref = extension.ref
            if extension.id == CORE_ID:
                raise KernelError("reserved_id", "The id core belongs to the bundled Core.", source=source)
            if expected is not None and ref != expected:
                raise KernelError("source_mismatch", f"Expected {expected}, but the source provides {ref}.",
                                  expected=expected, actual=ref, source=source)
            if digest is not None and extension.digest != digest:
                raise KernelError("source_mismatch", f"The source gives other files for {ref} than the project "
                                  "recorded: somebody changed them without a new version. Ask for one. Or look at the "
                                  f"files and, if they are right, put their digest into {PROJECT_FILE}: "
                                  f"{extension.digest}", expected=digest, actual=extension.digest, source=source)
            yield extension

    def matching(self, extension: Extension, records: dict[str, Installed] | None = None) -> Installed | None:
        """Return the matching index record, refusing other files under the same version."""
        ref, digest = extension.ref, extension.digest
        known = (self.index() if records is None else records).get(ref)
        if known is not None and known.digest != digest:
            raise KernelError("version_conflict", f"{ref} is already installed with other content. "
                              "Publish a new version or uninstall it first.",
                              extension=ref, installed=known.digest, candidate=digest)
        return known

    def publish(self, extension: Extension, source: str, relative: bool) -> tuple[Extension, InstallStatus]:
        """Publish the staged files, repeating the conflict check under the store lock."""
        with self._locked():
            return self._publish(extension, source, relative)

    def _publish(self, extension: Extension, source: str, relative: bool) -> tuple[Extension, InstallStatus]:
        ref, digest = extension.ref, extension.digest
        records = self.index()
        known = self.matching(extension, records)
        if known is not None and known.source == source and relative and not known.relative:
            self._write_index({**records, ref: replace(known, relative=True)})
        if known is not None and self.is_intact(ref):
            return self.load(ref), "unchanged"
        target = self._folder(ref)
        ensure_dir(self.directory, target.parent.name)
        if target.exists():
            shutil.rmtree(target)
        os.rename(extension.root, target)
        # Restoring the same files leaves the first installation's source in the index.
        if known is None:
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self._write_index({**records, ref: Installed(ref, source, digest, now, relative)})
        return self.load(ref), "installed" if known is None else "restored"

    def is_intact(self, ref: str) -> bool:
        """Tell whether a version is installed and its files are as they were copied."""
        record = self.index().get(ref)
        try:
            return record is not None and folder_digest(self._folder(ref), installed=True) == record.digest
        except KernelError:
            return False

    def uninstall(self, ref: str) -> None:
        """Remove one installed version. Projects that use it will report it as missing."""
        with self._locked():
            records = self.index()
            if records.pop(ref, None) is None:
                raise self.not_installed(ref)
            self._write_index(records)
            folder = self._folder(ref)
            if folder.exists():
                shutil.rmtree(folder)
            if not any(folder.parent.iterdir()):
                folder.parent.rmdir()


def _order(ref: str) -> tuple[str, tuple[int, ...]]:
    identifier, release = split_ref(ref)
    return identifier, version_key(release or "0.0.0")


def fetch_and_install(store: ExtensionStore, sources: Sources, source: str, *, base: Path,
                      expected: str | None = None, digest: str | None = None,
                      agree: Agree | None = None) -> tuple[Extension, InstallStatus]:
    """Fetch a source and install what it provides.

    ``expected`` fixes the ``id@version`` and ``digest`` the files, ``agree`` may refuse.
    """
    extension_id = split_ref(expected)[0] if expected else None
    with sources.fetch(source, base=base, extension_id=extension_id) as fetched:
        with store.stage(fetched.folder, fetched.source, expected=expected, digest=digest) as extension:
            if agree is not None:
                agree(extension, fetched.source)
            return store.publish(extension, fetched.source, fetched.relative)
