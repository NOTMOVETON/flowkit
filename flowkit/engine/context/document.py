"""Compose Markdown without mutating delivery history or interpreting input as a template."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import re

from ..model import EngineError, Project
from ..validation import json_text
from .parts import Part
from .routing import resolve


@dataclass(frozen=True)
class Context:
    text: str
    delivered: dict[str, str]
    sources: list[str]


class Document:
    """Only acknowledgeable parent sections may be suppressed by an earlier delivery."""

    def __init__(self, project: Project, received: dict[str, str], limit_bytes: int | None):
        self.scope = sha256(str(project.root).encode()).hexdigest()
        self.received = received
        self.limit_bytes = limit_bytes
        self.delivered: dict[str, str] = {}
        self.sources: list[str] = []
        self.chunks: list[str] = []
        self.size = 0

    def add(self, source: str, text: str, *, slot: str = "", explicit: bool = False,
            sources: list[str] | None = None) -> None:
        text = text.strip("\n")
        if not text:
            return
        if slot:
            key = f"{self.scope}:{slot}"
            digest = sha256(text.encode()).hexdigest()
            if key in self.delivered or (not explicit and self.received.get(key) == digest):
                return
            self.delivered[key] = digest

        # The final document uses two line breaks between fragments and one at EOF.
        self.size += len(text.encode()) + (2 if self.chunks else 1)
        if self.limit_bytes is not None and self.size > self.limit_bytes:
            raise EngineError(
                "context_overflow", f"Context exceeds the byte limit at {source}.",
                source=source, required_bytes=self.size, limit_bytes=self.limit_bytes,
            )
        self.chunks.append(text)
        self.sources.extend(sources or [source])

    def finish(self) -> Context:
        return Context("\n\n".join(self.chunks) + ("\n" if self.chunks else ""),
                       self.delivered, self.sources)


def fenced_yaml(data: str) -> str:
    """A literal fence inside a schema comment or supplied value must stay inside the block."""
    longest = max((len(ticks) for ticks in re.findall(r"`+", data)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}yaml\n{data}" + ("" if data.endswith("\n") else "\n") + fence


_MISSING = object()
_SLOT = re.compile(r"\{\{\s*([a-zA-Z_][\w-]*(?:\.[\w-]+)+)\s*\}\}")


def render_part(
    project: Project, part: Part, inputs: dict | None, input_schema: dict | None = None,
) -> str:
    """Interpolate declared instruction sources in a single pass, never project content."""
    if not part.source.startswith(("package:", "project:")) or "{{" not in part.text:
        return part.text

    def substitute(match: re.Match[str]) -> str:
        path = match[1]
        if path.startswith("task."):
            value = inputs
            schema = input_schema
            for key in path.split(".")[1:]:
                # Closed objects catch misspelled field names even in a preview.
                # Open or pattern-based objects may acquire keys at execution.
                if isinstance(schema, dict):
                    fields = schema.get("properties", {})
                    if (schema.get("additionalProperties") is False
                            and key not in fields and not schema.get("patternProperties")):
                        raise EngineError("invalid_template", "The task field is not declared.",
                                          source=part.source, name=path)
                    schema = fields.get(key)
                value = value.get(key, _MISSING) if isinstance(value, dict) else _MISSING
            if value is _MISSING:
                return f"[{path} not supplied]"
            if isinstance(value, str) and not re.search(r"[\r\n`]", value):
                return value
            return json_text(value).replace("`", "\\u0060")
        if part.source.startswith("project:") and path.endswith(".description"):
            return resolve(project, path.removesuffix(".description")).skill["description"]
        raise EngineError("invalid_template", "Unknown instruction variable.",
                          source=part.source, name=path)

    return _SLOT.sub(substitute, part.text)
