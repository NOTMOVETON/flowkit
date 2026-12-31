"""Configured paths: relative to an owner, outside the project only with an approval."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

from ..errors import KernelError
from ..extensions.approvals import Approvals
from ..fields import fields, mapping, string
from ..io.files import checked_path, read_text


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

    def resolve(self, base: str, path: str, label: str) -> Path:
        """Return the absolute path meant by ``path`` written in the folder ``base``.

        The path may not exist yet. Outside the project it needs an approved folder.
        """
        if "\0" in path or not path.strip():
            raise KernelError("invalid_path", f"Invalid path in {label}.", path=path, field=label)
        target = Path(os.path.abspath(self.root / base / path))
        if not target.is_relative_to(self.root) and not self.approvals.path_allowed(self.root, target):
            raise KernelError("path_not_approved", f"{label} points outside the project: {target}. A person can "
                              f"approve it with: flowkit allow-path {target}", path=str(target), field=label)
        return target

    def existing(self, base: str, path: str, label: str, *, directory: bool) -> Path:
        """Resolve a path that must exist and contain no symbolic links."""
        return checked_path(self.resolve(base, path, label), directory=directory)

    def read(self, base: str, source: TextSource, label: str) -> str:
        """Return the text of a declaration, reading its file when it names one."""
        if source.file is None:
            return source.text or ""
        target = self.existing(base, source.file, label, directory=False)
        # Start at the file system root so that every ancestor is opened without following links.
        return read_text(Path(target.anchor), target.relative_to(target.anchor).as_posix(), reject_hardlinks=True)
