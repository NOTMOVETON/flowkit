"""Configured paths: relative to an owner, outside the project only with an approval."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

from ..errors import KernelError
from ..extensions.approvals import Approvals, allow_path_command
from ..fields import fields, mapping, string
from ..io.files import checked_path, read_text
from ..io.paths import PRIVATE_FOLDERS, SECRETS_FOLDER, among_secrets, real_path


@dataclass(frozen=True)
class TextSource:
    """Text written in a declaration, or the path of a file with it."""

    text: str | None = None
    file: str | None = None


def parse_text_source(value: object, label: str) -> TextSource:
    """Read ``text`` or ``{file: path}``."""
    if isinstance(value, str):
        return TextSource(text=string(value, label))
    node = fields(mapping(value, label), ("file",), label, required=("file",))
    return TextSource(file=string(node["file"], f"{label} file"))


class Locations:
    """Resolve the configured paths of one project."""

    def __init__(self, root: Path, approvals: Approvals) -> None:
        self.root = root
        self.approvals = approvals

    def resolve(self, base: str, path: str, label: str, *, directory: bool = True) -> Path:
        """Return the absolute path meant by ``path`` written in the folder ``base``, with links followed.

        The path may not exist yet; ``directory`` tells what it is to be. Where it really leads outside the
        project, it needs an approval. Files also stay out of .git and .flowkit.
        """
        if "\0" in path or not path.strip():
            raise KernelError("invalid_path", f"Invalid path in {label}.", path=path, field=label)
        target = real_path(self.root / base, path)
        self.approvals.refuse_private(target)
        # The path as written counts too: the folder itself may be a link to another place.
        written = Path(os.path.abspath(self.root / base / path))
        if any(among_secrets(self.root, item) for item in (target, written)):
            raise KernelError("invalid_path", f"{label} names a file in {SECRETS_FOLDER}. Its content would be given "
                              "to agents, so no configured path may lead there.", path=path, field=label)
        if not directory:
            for item in (written, target):
                inner = item.relative_to(self.root) if item.is_relative_to(self.root) else item
                if private := PRIVATE_FOLDERS.intersection(inner.parts):
                    raise KernelError("invalid_path", f"{label} names a file in {' or '.join(sorted(private))}. "
                                      "Move it outside the private folders and update the path.",
                                      path=path, field=label)
        if not target.is_relative_to(self.root) and not self.approvals.path_allowed(self.root, target):
            raise KernelError("path_not_approved", f"{label} points outside the project: {target}. A person can "
                              f"approve it with: {allow_path_command(self.root, target, directory=directory)}",
                              path=str(target), field=label)
        return target

    def existing(self, base: str, path: str, label: str, *, directory: bool) -> Path:
        """Resolve a path that must exist."""
        target = self.resolve(base, path, label, directory=directory)
        try:
            return checked_path(target, directory=directory)
        except KernelError as exc:
            what = "does not exist" if exc.code == "missing_file" else f"cannot be used: {exc.message}"
            raise KernelError(exc.code, f"{label} names {path}, which {what}", **{**exc.details, "path": str(target),
                                                                                  "field": label}) from exc

    def read(self, base: str, source: TextSource, label: str) -> str:
        """Return the text of a declaration, reading its file when it names one."""
        if source.file is None:
            return source.text or ""
        target = self.existing(base, source.file, label, directory=False)
        # Start at the file system root so that every ancestor is opened without following links.
        return read_text(Path(target.anchor), target.relative_to(target.anchor).as_posix(), reject_hardlinks=True)
