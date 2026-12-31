"""Look for the folder of an instance that was moved without telling FlowKit."""

from __future__ import annotations

import os
from pathlib import Path
import shlex
from typing import Collection

from ..errors import KernelError
from ..extensions.model import CORE_ID
from .config import InstanceEntry, ProjectConfig
from .instance import INSTANCE_FILE, load_instance

# A search that is only a hint must not go through a huge tree.
_MAX_FOLDERS = 20_000
_MAX_NAMED = 5


def _unconnected(root: Path, connected: Collection[str]) -> list[str]:
    """List folders of the project that have an instance file but are not connected."""
    found = []
    for count, (current, folders, files) in enumerate(os.walk(root)):
        if count >= _MAX_FOLDERS:
            break
        folders[:] = sorted(name for name in folders if not name.startswith(".") and name != "node_modules")
        path = Path(current).relative_to(root).as_posix()
        if INSTANCE_FILE in files and path not in connected:
            found.append(path)
    return found


def explain_missing(root: Path, config: ProjectConfig, entry: InstanceEntry, address: str) -> KernelError:
    """Build the error for a connected folder without an instance file, with what to do about it.

    Which extension the lost instance had is not written anywhere else, so every folder counts whose
    extension this project uses; one with the same name is preferred.
    """
    candidates = []
    for path in _unconnected(root, {item.path for item in config.instances}):
        try:
            extension = load_instance(root, path).extension
        except KernelError:
            continue
        if extension == CORE_ID or extension in config.extensions:
            candidates.append((path, extension))
    same_name = [item for item in candidates if Path(item[0]).name == Path(entry.path).name]
    likely = same_name or candidates
    remove = f"flowkit disconnect {address}"
    if not likely:
        return KernelError("missing_file", f"{entry.path} has no {INSTANCE_FILE}: the folder was deleted or moved. "
                           f"Restore it, or remove the instance with: {remove}", path=entry.path, commands=[remove])
    commands = [f"{remove} && {_connect(config, entry, address, *item)}" for item in likely[:_MAX_NAMED]]
    names = ", ".join(path for path, _ in likely[:_MAX_NAMED])
    return KernelError("missing_file", f"{entry.path} has no {INSTANCE_FILE}. The folder seems to have moved to "
                       f"{names}. Tell FlowKit with: {' or '.join(commands)}", path=entry.path, commands=commands,
                       moved_to=[path for path, _ in likely[:_MAX_NAMED]])


def _connect(config: ProjectConfig, entry: InstanceEntry, address: str, path: str, extension: str) -> str:
    """Write the command that connects the found folder under the name the instance had."""
    pin = config.extensions.get(extension)
    reference = extension if pin is None else _folder(pin.path) if pin.path is not None else pin.ref
    name = address.rpartition(".")[2]
    named = "" if Path(path).name == name else f" --name {name}"
    return f"flowkit connect {shlex.quote(reference)} {shlex.quote(path)}{named}"


def _folder(path: str) -> str:
    return path if path.startswith((".", "/")) else f"./{path}"
