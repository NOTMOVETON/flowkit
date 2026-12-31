"""Where the extensions are, and a project to use them in."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flowkit.kernel import api

REPOSITORY = Path(__file__).resolve().parents[2]
EXAMPLES = REPOSITORY / "examples/extensions"
FOLDERS = {
    "core": api.BUNDLED / "core", "authoring": api.BUNDLED / "authoring",
    "template": api.BUNDLED / "authoring/template",
    "minimal": EXAMPLES / "minimal", "reading-list": EXAMPLES / "reading-list",
    "signature": EXAMPLES / "signature",
}


class Place:
    """A project folder driven through ``dispatch`` only."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def call(self, command: str, *, session: str = "s1", human: bool = True, **args: Any) -> dict[str, Any]:
        return api.dispatch(command, args, session=session, human=human, root=self.root)

    def ok(self, command: str, **args: Any) -> dict[str, Any]:
        result = self.call(command, **args)
        assert result["ok"], result
        return result

    def fails(self, command: str, **args: Any) -> str:
        """Return the code of the error."""
        result = self.call(command, **args)
        assert not result["ok"], result
        return result["error"]["code"]

    def text(self, address: str | None = None, **args: Any) -> str:
        """Return what ``open`` gives, complete."""
        return self.ok("open", full=True, **args, **({"address": address} if address else {}))["text"]

    def write(self, path: str, text: str) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
