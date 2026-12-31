"""Run git for a project that lies in a repository."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess

from ..errors import KernelError
from .files import read_text, write_text

_TIMEOUT = 30


def run_git(root: Path, *arguments: str) -> str:
    """Run a git command in a folder and return its output."""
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


def near_repository(root: Path) -> bool:
    """Tell without running git whether a folder seems to lie in a repository."""
    return any(os.path.lexists(folder / ".git") for folder in (root, *root.parents))


def ignore_folder(root: Path, folder: str) -> bool:
    """Add a folder to ``.gitignore`` of the project; return whether the line was missing."""
    try:
        current = read_text(root, ".gitignore")
    except KernelError as exc:
        if exc.code != "missing_file":
            raise
        current = ""
    if any(line.strip().strip("/") == folder for line in current.splitlines()):
        return False
    separator = "" if not current or current.endswith("\n") else "\n"
    write_text(root, ".gitignore", f"{current}{separator}{folder}/\n")
    return True


def ignored_by_git(root: Path) -> frozenset[str]:
    """List what the ignore rules of git leave out below a folder, relative to it.

    A folder that is ignored as a whole is listed instead of its files. Nothing is listed outside
    a repository or when git cannot be asked.
    """
    if not near_repository(root):
        return frozenset()
    try:
        listed = run_git(root, "-c", "core.fsmonitor=false", "ls-files", "--others", "--ignored", "--exclude-standard",
                         "--directory", "-z")
    except KernelError:
        return frozenset()
    return frozenset(path.rstrip("/") for path in listed.split("\0") if path)
