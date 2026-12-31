"""Let git merge the files FlowKit writes with ``merge-file``."""

from __future__ import annotations

import os
from pathlib import Path
import re
from typing import Any

from ..errors import KernelError
from ..io.files import list_entries, read_text, write_text
from ..io.git import near_repository, run_git
from ..io.paths import join
from ..project.instance import load_instance
from ..project.mapfile import MAP_FILE
from ..project.tree import Project
from .closing import ARCHIVE_FILE
from .parts import parts_of

ATTRIBUTES = ".gitattributes"
DRIVER = "flowkit"
# git replaces the placeholders with files relative to the top of the working tree and quotes the path.
COMMAND = "flowkit merge-file -- %O %A %B %P"
_BEGIN = "# FlowKit merges these files by record and field. The command setup-git keeps this list."
_END = "# End of the FlowKit list."


def merged_files(project: Project) -> list[str]:
    """List the files of the project that FlowKit can merge, relative to its root."""
    files = {project.root / join(path, MAP_FILE) for path in project.addresses}
    for broken in project.broken.values():
        files.update(_files_of_broken(project.root, broken.path))
    for instance in project.instances.values():
        parts = parts_of(instance)
        files.update(part.file for part in parts.values())
        if any(part.kind == "works" for part in parts.values()):
            files.add(instance.places["archive"] / ARCHIVE_FILE)
    # Places outside the project belong to another repository, if to any.
    return sorted(file.relative_to(project.root).as_posix() for file in files if file.is_relative_to(project.root))


def _files_of_broken(root: Path, path: str) -> set[Path]:
    """List the state files of an instance whose extension is not known now, as far as they exist."""
    try:
        places = load_instance(root, path).places
    except KernelError:
        places = {"state": "state", "archive": "archive"}
    folders = [Path(os.path.abspath(root / path / place)) for place in places.values()]
    return {folder / name for folder in folders if folder.is_relative_to(root)
            for name in list_entries(root, folder.relative_to(root).as_posix()) if name.endswith(".yaml")}


def _pattern(path: str) -> str:
    """Write a path as a pattern of ``.gitattributes`` that matches only that file."""
    escaped = "/" + re.sub(r"([\\*?\[])", r"\\\1", path)
    if not re.search(r'[\s"]', escaped):
        return escaped
    return '"' + escaped.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _with_block(text: str, block: str) -> str:
    """Replace the list of FlowKit in the text of ``.gitattributes``, or append it."""
    begin = text.find(_BEGIN)
    end = text.find(_END, begin)
    if begin >= 0 and end >= 0:
        return text[:begin] + block + text[end + len(_END):].removeprefix("\n")
    return text + ("" if not text or text.endswith("\n") else "\n") + block


def _in_repository(root: Path) -> bool:
    try:
        return run_git(root, "rev-parse", "--is-inside-work-tree").strip() == "true"
    except KernelError as exc:
        if "not a git repository" in exc.message:
            return False
        raise


def setup_git(project: Project) -> dict[str, Any]:
    """Name the merge driver in ``.gitattributes`` and in the local configuration. Safe to repeat."""
    root = project.root
    if not _in_repository(root):
        raise KernelError("not_a_repository", "The project does not lie in a git repository.", root=str(root))
    files = merged_files(project)
    block = "\n".join([_BEGIN, *(f"{_pattern(path)} merge={DRIVER}" for path in files), _END]) + "\n"
    current = _attributes(root)
    updated = _with_block(current, block)
    if updated != current:
        write_text(root, ATTRIBUTES, updated)
    run_git(root, "config", "--local", f"merge.{DRIVER}.name", "FlowKit maps and state")
    run_git(root, "config", "--local", f"merge.{DRIVER}.driver", COMMAND)
    return {"attributes": str(root / ATTRIBUTES), "changed": updated != current, "files": files, "driver": COMMAND}


def _attributes(root: Path) -> str:
    try:
        return read_text(root, ATTRIBUTES)
    except KernelError as exc:
        if exc.code != "missing_file":
            raise
        return ""


def refresh_git(project: Project) -> dict[str, Any]:
    """Keep the list in ``.gitattributes`` right after instances changed, if the project has one.

    The instances are changed already, so a failure is returned under ``git_problem``.
    """
    try:
        if near_repository(project.root) and _BEGIN in _attributes(project.root):
            setup_git(project)
    except KernelError as exc:
        return {"git_problem": exc.as_dict()}
    return {}


def driver_missing(root: Path) -> bool:
    """Tell whether ``.gitattributes`` names the merge driver but git does not know it here, as after a clone."""
    try:
        if not near_repository(root) or f"merge={DRIVER}" not in _attributes(root):
            return False
        return not run_git(root, "config", "--default", "", "--get", f"merge.{DRIVER}.driver").strip()
    except KernelError:
        return False
