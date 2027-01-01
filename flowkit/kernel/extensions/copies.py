"""An editable copy of an installed extension, with its source recorded."""

from __future__ import annotations

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from ..errors import KernelError
from ..fields import split_ref
from ..io import yaml
from ..io.files import checked_path, ensure_dir, write_text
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


def _publish(stage: Path, target: Path) -> None:
    """Publish the complete payload only after reserving a new destination."""
    try:
        target.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise KernelError("already_exists", f"Choose a new folder: {target} already exists.", path=str(target)) from exc
    try:
        os.replace(stage, target)
    except OSError:
        target.rmdir()
        raise


def copy_installed(store: ExtensionStore, sources: Sources, approvals: Approvals, root: Path,
                   ref: str, folder: str) -> dict[str, Any]:
    """Copy the checked installed bytes into a new folder in this project."""
    relative = relative_path(folder, "copy destination")
    target = root / relative
    if relative == "." or PRIVATE_FOLDERS.intersection(Path(relative).parts):
        raise KernelError("invalid_path", "Choose a new project folder outside private folders.", path=folder)
    approvals.refuse_private(target)
    approvals.refuse_folder_approval_overlap(target)
    parent = _existing_parent(target)
    if target.exists() or target.is_symlink():
        raise KernelError("already_exists", f"Choose a new folder: {target} already exists.", path=str(target))
    if split_ref(ref)[0] == CORE_ID:
        raise KernelError("reserved_id", "Core belongs to FlowKit. Choose an installed extension.", extension=ref)
    selected = store.resolve(ref)
    try:
        with TemporaryDirectory(prefix=".flowkit-copy-", dir=parent) as temporary:
            stage = Path(temporary) / "payload"
            stage.mkdir(mode=0o700)
            record = store.copy_installed(selected, stage)
            source = describe_installed(sources, record)
            write_text(stage, ORIGIN_FILE, yaml.dump({"format": 1, **source, "digest": record.digest}))
            ensure_dir(root, target.parent.relative_to(root).as_posix())
            _publish(stage, target)
    except OSError as exc:
        raise KernelError("file_error", f"Cannot create the extension copy at {target}. Choose a writable folder.",
                          path=str(target)) from exc
    return {"extension": record.ref, "path": str(target), "digest": record.digest}
