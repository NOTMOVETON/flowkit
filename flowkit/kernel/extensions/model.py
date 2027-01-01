"""One loaded extension, wherever its files come from."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from ..errors import KernelError
from ..io.files import checked_path, read_text
from ..io.paths import relative_path

CORE_ID = "core"
MANIFEST_FILE = "extension.yaml"
Origin = Literal["bundled", "installed", "working"]


def excluded(component: str) -> bool:
    """Tell whether a file or folder name never belongs to an extension."""
    return component.startswith(".") or component in {"__pycache__", "node_modules"}


@dataclass(frozen=True)
class Extension:
    """A validated extension.

    ``manifest`` is normalized: shorthand forms are expanded and defaults filled in. ``digest``
    covers the files as they are now and is absent for working folders. ``modified`` tells that
    installed files differ from what was installed.
    """

    id: str
    version: str
    root: Path
    manifest: dict[str, Any]
    origin: Origin
    digest: str | None = None
    modified: bool = False

    @property
    def ref(self) -> str:
        """``id@version``."""
        return f"{self.id}@{self.version}"

    @property
    def description(self) -> str:
        """What the extension is for."""
        return self.manifest["description"]

    @property
    def operations(self) -> dict[str, dict]:
        """Declared operations by name."""
        return self.manifest["operations"]

    @property
    def programs(self) -> dict[str, dict]:
        """Declared programs by name."""
        return self.manifest["programs"]

    @property
    def has_code(self) -> bool:
        """Whether anything in the extension runs on the computer, so that a person has to approve it."""
        return bool(self.operations or self.programs)

    def read(self, relative: str, *, reject_hardlinks: bool = False) -> str:
        """Read a text file that belongs to the extension."""
        return read_text(self.root, self._own(relative), reject_hardlinks=reject_hardlinks)

    def file(self, relative: str) -> Path:
        """Return the full path of a file that belongs to the extension."""
        return checked_path(self.root / self._own(relative), directory=False)

    def _own(self, relative: str) -> str:
        path = relative_path(relative, "extension file")
        if any(excluded(part) for part in path.split("/")):
            raise KernelError("invalid_path", f"{relative} cannot belong to an extension.",
                              path=relative, extension=self.ref)
        return path
