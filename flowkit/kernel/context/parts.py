"""Expand sections into ordered text parts and fill their placeholders.

References, cycles and files of an extension were checked when it was loaded
(:mod:`flowkit.kernel.extensions.assemblies`). Expansion keeps its own limits because local
replacements can multiply what an extension declares.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Mapping, Sequence

from ..errors import KernelError
from ..extensions.assemblies import BUILTIN_PARTS
from ..extensions.model import CORE_ID, Extension
from ..project.locations import TextSource
from ..project.tree import Instance
from ..schema import json_text
from .sources import Sources

_MAX_DEPTH = 96
_MAX_REFERENCES = 4096
_MISSING = object()
_PLACEHOLDER = re.compile(r"\{\{\s*([a-zA-Z_][\w-]*(?:\.[\w-]+)+)\s*\}\}")


@dataclass(frozen=True)
class Owner:
    """An extension at the place it is used. A one-off call has no instance."""

    extension: Extension
    instance: Instance | None = None

    @property
    def address(self) -> str:
        """The prefix of skill addresses: ``robotics.arm`` or ``ext:research``."""
        return self.instance.address if self.instance else f"ext:{self.extension.id}"


@dataclass(frozen=True)
class Part:
    """One text fragment, or a selection of state parts to show in its place.

    ``template`` marks instruction texts whose placeholders are filled in; everything else is
    data and stays as written.
    """

    name: str
    text: str = ""
    template: bool = False
    state_fields: tuple[str, ...] = ()


class _Expander:
    def __init__(self, owner: Owner, sources: Sources, where: str, replace: Mapping[str, dict]) -> None:
        self.owner = owner
        self.sources = sources
        self.where = where
        self.replace = replace
        self.depth = 0
        self.visits = 0

    def section(self, extension: Extension, spec: dict, name: str, scopes: tuple[dict, ...], replacing: bool,
                ) -> list[Part]:
        if "text" in spec:
            return [Part(name, spec["text"], template=True)]
        if "file" in spec:
            return [Part(name, extension.read(spec["file"]), template=True)]
        if "state_fields" in spec:
            return [Part(name, state_fields=tuple(spec["state_fields"]))]
        local = {key: item for key, item in spec.items() if key != "assemble"}
        return [part for reference in spec["assemble"]
                for part in self.reference(extension, reference, (local, *scopes), replacing)]

    def reference(self, extension: Extension, name: str, scopes: tuple[dict, ...], replacing: bool) -> list[Part]:
        self.visits += 1
        if self.visits > _MAX_REFERENCES or self.depth >= _MAX_DEPTH:
            raise KernelError("assembly_limit", f"{self.where}: too many or too deep assembly references.",
                              field=self.where, reference=name)
        self.depth += 1
        try:
            if replacing and extension is self.owner.extension and name in self.replace:
                return self.replacement(name)
            if name in BUILTIN_PARTS:
                text = self.sources.builtin(self.owner.instance, name)
                return [Part(name, text)] if text else []
            key = name
            if name.startswith(CORE_ID + "."):
                extension, scopes, key = self.sources.core, (), name[len(CORE_ID) + 1:]
            spec = next((scope[key] for scope in (*scopes, extension.manifest["assemblies"]) if key in scope), None)
            if spec is None:
                raise KernelError("unknown_assembly", f"{self.where}: unknown assembly {name!r}.",
                                  field=self.where, reference=name)
            return self.section(extension, spec, name, scopes, replacing)
        finally:
            self.depth -= 1

    def replacement(self, name: str) -> list[Part]:
        """Put the instance's section here. Inside it names mean the original assemblies."""
        spec = self.replace[name]
        if "file" in spec:
            assert self.owner.instance is not None
            label = f"{self.where} replace {name}"
            return [Part(name, self.sources.local_text(self.owner.instance, TextSource(file=spec["file"]), label),
                         template=True)]
        return self.section(self.owner.extension, spec, name, (), False)


def expand(owner: Owner, sections: Sequence[dict], sources: Sources, *, where: str,
           replace: Mapping[str, dict] | None = None) -> list[Part]:
    """Expand normalized sections of ``owner`` in order.

    ``replace`` maps assembly names to the sections an instance uses instead. Every use of the
    name by the extension itself is replaced; the inside of Core assemblies is not affected.
    """
    expander = _Expander(owner, sources, where, replace or {})
    return [part for section in sections for part in expander.section(owner.extension, section, where, (), True)]


def render(part: Part, values: Mapping[str, Any], schema: dict) -> str:
    """Fill ``{{task.<field>}}`` in one pass; inserted values are never read as placeholders."""
    if not part.template or "{{" not in part.text:
        return part.text

    def substitute(match: re.Match[str]) -> str:
        path = match[1]
        head, *keys = path.split(".")
        if head != "task":
            raise KernelError("invalid_template", f"Unknown placeholder {path!r} in {part.name}. Use task.<field>.",
                              part=part.name, name=path)
        value: Any = values
        declared: Any = schema
        for key in keys:
            # A closed object reveals a misspelled field even when no value was given.
            if isinstance(declared, dict):
                known = declared.get("properties", {})
                if (declared.get("additionalProperties") is False and key not in known
                        and not declared.get("patternProperties")):
                    raise KernelError("invalid_template", f"{part.name} uses {path!r}, which the contract does not "
                                      "declare.", part=part.name, name=path)
                declared = known.get(key)
            value = value.get(key, _MISSING) if isinstance(value, Mapping) else _MISSING
        if value is _MISSING:
            return f"[{path} not supplied]"
        if isinstance(value, str) and not re.search(r"[\r\n`]", value):
            return value
        return json_text(value).replace("`", "\\u0060")

    return _PLACEHOLDER.sub(substitute, part.text)
