"""Let git merge the files FlowKit writes with ``merge-file``."""

from __future__ import annotations

import os
from pathlib import Path
import re
from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..io.files import list_entries, read_text, write_text
from ..io.git import ignore_folder, ignore_missing, near_repository, run_git
from ..io.paths import join
from ..project.instance import load_instance
from ..project.mapfile import MAP_FILE
from .parts import parts_of

if TYPE_CHECKING:
    from .service import State

ATTRIBUTES = ".gitattributes"
DRIVER = "flowkit"
# Git shell-quotes the logical path in %P. Keep it as an argument and quote it again only for the printed advice.
# A field conflict has a merged file already; a work cycle must keep all three stages for manual resolution.
# For other failures only, ask Git to merge by line. Use stable labels in the conflict marks.
COMMAND = ("""set -- %O %A %B %P; o=$(flowkit merge-file -- "$@" 2>&1); s=$?; """
           """case $s in 126|127) o='flowkit does not run here';; esac; printf '%%s\\n' "$o" >&2; """
           """nl=$(printf '\\n.'); nl=${nl%%.}; """
           """case "$s:$o" in 0:*|1:"error:${nl}  code: merge_conflict${nl}"*|1:"error:${nl}  code: work_cycle${nl}"*) ;; """
           """*) git merge-file -L ours -L base -L theirs -- "$2" "$1" "$3"; """
           """if [ "$?" -le 127 ]; then echo 'flowkit did not merge this file, so git merged it by line.' >&2; """
           """else echo 'Neither flowkit nor git could merge this file.' >&2; fi; """
           """printf '%%s%%s\\n' 'Finish it by hand, or remove the cause and repeat in the top folder of the """
           """repository: git checkout --merge --' "$(git rev-parse --sq-quote "$4")" >&2; s=1;; esac; exit $s""")
_DRIVER_SETTINGS = ((f"merge.{DRIVER}.name", "FlowKit maps and state"), (f"merge.{DRIVER}.driver", COMMAND))
# What FlowKit remembers about this machine.
_LOCAL_FOLDER = ".flowkit"
_BEGIN = "# FlowKit merges these files by record and field. The command setup-git keeps this list."
_END = "# End of the FlowKit list."


def merged_files(state: State) -> list[str]:
    """List the files of the project that FlowKit can merge, relative to its root."""
    project = state.storage.project
    files = {project.root / join(path, MAP_FILE) for path in project.addresses}
    for broken in project.broken.values():
        files.update(_files_of_broken(project.root, broken.path))
    for instance in project.instances.values():
        files.update(file for part in parts_of(instance).values() for file in state.files_of(part))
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


def setup_git(state: State) -> dict[str, Any]:
    """Name the merge driver in ``.gitattributes`` and in the local configuration, and keep the machine-local
    folder of FlowKit out of git. Safe to repeat."""
    done = _set_driver(state)
    try:
        ignored = ignore_folder(state.storage.root, _LOCAL_FOLDER)
    except KernelError as exc:  # The driver is set all the same.
        return {**done, "gitignore_problem": exc.as_dict()}
    return {**done, **({"gitignore_updated": True} if ignored else {})}


def setup_git_needed(state: State) -> bool | None:
    """Check Git setup without changing it. Outside a working tree return ``None``."""
    root = state.storage.root
    if not near_repository(root) or not _in_repository(root):
        return None
    current, updated = _attributes_update(root, merged_files(state))
    return (updated != current or any(_local_setting(root, key) != value for key, value in _DRIVER_SETTINGS)
            or ignore_missing(root, _LOCAL_FOLDER))


def _local_setting(root: Path, key: str) -> str:
    return run_git(root, "config", "--local", "--default", "", "--get", key).removesuffix("\n")


def _set_driver(state: State) -> dict[str, Any]:
    root = state.storage.root
    if not _in_repository(root):
        raise KernelError("not_a_repository", "The project does not lie in a git repository.", root=str(root))
    files = merged_files(state)
    current, updated = _attributes_update(root, files)
    if updated != current:
        write_text(root, ATTRIBUTES, updated)
    for key, value in _DRIVER_SETTINGS:
        if _local_setting(root, key) != value:
            run_git(root, "config", "--local", key, value)
    return {"attributes": str(root / ATTRIBUTES), "changed": updated != current, "files": files, "driver": COMMAND}


def _attributes_update(root: Path, files: list[str]) -> tuple[str, str]:
    block = "\n".join([_BEGIN, *(f"{_pattern(path)} merge={DRIVER}" for path in files), _END]) + "\n"
    current = _attributes(root)
    return current, _with_block(current, block)


def _attributes(root: Path) -> str:
    try:
        return read_text(root, ATTRIBUTES)
    except KernelError as exc:
        if exc.code != "missing_file":
            raise
        return ""


def refresh_git(state: State) -> dict[str, Any]:
    """Keep the list in ``.gitattributes`` right after instances changed, if ``setup-git`` has made one.

    The answer has ``gitattributes_updated`` when the list was not right. The instances are changed already, so
    a failure is returned under ``git_problem``.
    """
    root = state.storage.root
    try:
        if near_repository(root) and _BEGIN in _attributes(root) and _set_driver(state)["changed"]:
            return {"gitattributes_updated": True}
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
