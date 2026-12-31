"""What ``merge-file`` may touch: only what git hands to its merge driver inside one project."""

from __future__ import annotations

from collections.abc import Callable, Mapping
import os
from pathlib import Path

from ..errors import KernelError
from ..extensions.approvals import Approvals
from ..io.paths import PRIVATE_FOLDERS, anchored, discover
from ..state.api import StateService

# git writes the versions into files with such names in the top folder of the working tree.
_TEMPORARY = ".merge_file_"


def merge_versions(here: Path, files: Mapping[str, str], logical: str, approvals: Approvals,
                   open_state: Callable[[Path], StateService]) -> tuple[StateService, dict[str, tuple[Path, str]]]:
    """Check the three versions of the file ``logical`` and return each as a base and a relative path.

    The state of the project that the file belongs to comes first.

    All paths are relative to ``here``. ``logical`` must name a map, state or archive file of an
    instance. The versions lie in the same project or are the temporary files of git.
    """
    target = _plain(here, logical)
    root = discover(_existing_folder(target))
    if root is None:
        raise KernelError("project_not_found", f"{logical} does not lie in a FlowKit project.", path=logical)
    state = open_state(root)
    if target.relative_to(root).as_posix() not in state.merged_files():
        raise KernelError("invalid_path", f"{logical} is not a map, state or archive file of an instance.",
                          path=logical)
    return state, {name: anchored(here, _version(here, path, root, approvals)) for name, path in files.items()}


def _plain(here: Path, path: str) -> Path:
    """Return an absolute path that no symbolic link leads elsewhere."""
    if "\0" in path:
        raise KernelError("invalid_path", "Invalid path.", path=path)
    absolute = Path(os.path.abspath(here / path))
    if os.path.realpath(absolute) != str(absolute):
        raise KernelError("invalid_path", f"{path} crosses a symbolic link.", path=path)
    return absolute


def _existing_folder(path: Path) -> Path:
    return next(folder for folder in path.parents if folder.is_dir())


def _version(here: Path, path: str, root: Path, approvals: Approvals) -> Path:
    file = _plain(here, path)
    approvals.refuse_private(file)
    of_git = (file.parent == here and file.name.startswith(_TEMPORARY) and root.is_relative_to(here)
              and os.path.lexists(here / ".git"))
    inside = (file.is_relative_to(root) and not PRIVATE_FOLDERS & set(file.relative_to(root).parts)
              and discover(_existing_folder(file)) == root)
    if not of_git and not inside:
        raise KernelError("invalid_path", f"{path} lies outside the project of the merged file.", path=path,
                          root=str(root))
    return file
