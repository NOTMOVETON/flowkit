"""The registry of state kinds, and reading and writing the files of parts."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

from ..errors import KernelError
from ..io import yaml
from ..io.files import read_text, write_text
from ..storage.content import anchored
from .document import DocumentKind
from .ops import pick
from .parts import Kind, Part
from .records import RecordsKind
from .works import WorksKind

# A new kind is added here and, with its contract field, to the manifest rules.
KINDS: Mapping[str, Kind] = MappingProxyType(
    {"works": WorksKind(), "records": RecordsKind(), "document": DocumentKind()})


def read_part(root: Path, part: Part) -> dict[str, Any]:
    """Return the content of a part as it is on disk now; a missing file is an empty part."""
    try:
        text = read_text(*anchored(root, part.file))
    except KernelError as exc:
        if exc.code == "missing_file":
            return {}
        raise
    try:
        data = yaml.load_value(text)
        if data is None:
            return {}
        if not isinstance(data, dict):
            raise KernelError("invalid_value", "Expected a mapping.")
        return KINDS[part.kind].load(part, data)
    except KernelError as exc:
        raise KernelError("invalid_state", f"{part.file}: {exc.message}", path=str(part.file),
                          reason=exc.as_dict()) from exc


def part_text(part: Part, content: dict[str, Any]) -> str:
    """Return the text of the file of a part with this content."""
    return yaml.dump(KINDS[part.kind].dump(part, content))


def write_part(root: Path, part: Part, content: dict[str, Any]) -> None:
    """Write the content of a part. The caller holds the project lock since before reading it."""
    write_text(*anchored(root, part.file), part_text(part, content))


def read_item(root: Path, part: Part, rest: str) -> Any:
    """Return a part, or with ``rest`` what lies at that dotted path in it; ``None`` when absent."""
    content = read_part(root, part)
    return pick(content, rest.split(".")) if rest else content
