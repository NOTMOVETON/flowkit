"""Prepare new project folders for extensions and copy installed versions into them."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterator

from ..errors import KernelError
from ..fields import split_ref
from ..io import yaml
from ..io.files import checked_path, publish_directory, write_text
from ..io.paths import PRIVATE_FOLDERS, relative_path
from .approvals import Approvals
from .model import CORE_ID
from .origin import describe_installed
from .sources import Sources
from .store import ExtensionStore

ORIGIN_FILE = ".flowkit-origin.yaml"


def _existing_parent(path: Path) -> Path:
    """Find an existing directory above the destination without taking any links."""
    for parent in path.parents:
        try:
            return checked_path(parent, directory=True)
        except KernelError as exc:
            if exc.code != "missing_file":
                raise
    raise KernelError("invalid_path", "Choose a destination inside the project.", path=str(path))


def working_path(approvals: Approvals, root: Path, folder: str) -> Path:
    """Keep the extension in a project subfolder outside private files."""
    relative = relative_path(folder, "extension folder")
    target = root / relative
    if relative == "." or PRIVATE_FOLDERS.intersection(Path(relative).parts):
        raise KernelError("invalid_path", "Choose a project subfolder outside private folders.", path=folder)
    approvals.refuse_private(target)
    return target


@contextmanager
def new_folder(approvals: Approvals, root: Path, folder: str, *, check: bool = False) -> Iterator[tuple[Path, Path]]:
    """Yield the staging folder and destination. Publish only on success outside a preview."""
    target = working_path(approvals, root, folder)
    approvals.refuse_folder_approval_overlap(target)
    parent = _existing_parent(target)
    if target.exists() or target.is_symlink():
        raise KernelError("already_exists", f"Choose a new folder: {target} already exists.", path=str(target))
    try:
        with TemporaryDirectory(prefix=".flowkit-copy-", dir=None if check else parent) as temporary:
            stage = Path(temporary) / "payload"
            stage.mkdir(mode=0o700)
            yield stage, target
            if not check:
                publish_directory(root, target.relative_to(root).as_posix(), stage)
    except OSError as exc:
        raise KernelError("file_error", f"Cannot create the extension at {target}. Choose a writable folder.",
                          path=str(target)) from exc


def copy_installed(store: ExtensionStore, sources: Sources, approvals: Approvals, root: Path,
                   ref: str, folder: str) -> dict[str, Any]:
    """Copy the checked installed bytes into a new folder in this project."""
    with new_folder(approvals, root, folder) as (stage, target):
        if split_ref(ref)[0] == CORE_ID:
            raise KernelError("reserved_id", "Core belongs to FlowKit. Choose an installed extension.", extension=ref)
        record = store.copy_installed(store.resolve(ref), stage)
        source = describe_installed(sources, record)
        write_text(stage, ORIGIN_FILE, yaml.dump({"format": 1, **source, "digest": record.digest}))
    return {"extension": record.ref, "path": str(target), "digest": record.digest}
