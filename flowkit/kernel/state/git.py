"""Let git merge the files FlowKit writes with ``merge-file``."""

from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
from typing import Any

from ..errors import KernelError
from ..io.files import read_text, write_text
from ..io.paths import join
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
_TIMEOUT = 30


def merged_files(project: Project) -> list[str]:
    """List the files of the project that FlowKit can merge, relative to its root."""
    files = {project.root / join(path, MAP_FILE) for path in project.addresses}
    for instance in project.instances.values():
        parts = parts_of(instance)
        files.update(part.file for part in parts.values())
        if any(part.kind == "works" for part in parts.values()):
            files.add(instance.places["archive"] / ARCHIVE_FILE)
    # Places outside the project belong to another repository, if to any.
    return sorted(file.relative_to(project.root).as_posix() for file in files if file.is_relative_to(project.root))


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


def _git(root: Path, *arguments: str) -> str:
    environ = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    # Variables of a surrounding git command would redirect ours to another repository.
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        environ.pop(key, None)
    try:
        done = subprocess.run(["git", "-C", str(root), *arguments], env=environ, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, errors="replace", timeout=_TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise KernelError("git_failed", f"Cannot run git: {exc}") from exc
    if done.returncode:
        raise KernelError("git_failed", f"git failed: {done.stderr.strip()[-1000:]}", arguments=list(arguments))
    return done.stdout


def _in_repository(root: Path) -> bool:
    try:
        return _git(root, "rev-parse", "--is-inside-work-tree").strip() == "true"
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
    try:
        current = read_text(root, ATTRIBUTES)
    except KernelError as exc:
        if exc.code != "missing_file":
            raise
        current = ""
    updated = _with_block(current, block)
    if updated != current:
        write_text(root, ATTRIBUTES, updated)
    _git(root, "config", "--local", f"merge.{DRIVER}.name", "FlowKit maps and state")
    _git(root, "config", "--local", f"merge.{DRIVER}.driver", COMMAND)
    return {"attributes": str(root / ATTRIBUTES), "changed": updated != current, "files": files, "driver": COMMAND}
