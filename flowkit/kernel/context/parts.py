"""Expand sections into ordered text parts and fill their placeholders.

References, cycles and files of an extension were checked when it was loaded
(:mod:`flowkit.kernel.extensions.assemblies`). Expansion keeps its own limits because local
replacements can multiply what an extension declares.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Literal, Mapping, Sequence

from ..errors import KernelError
from ..extensions.assemblies import BUILTIN_PARTS
from ..extensions.model import CORE_ID, Extension
from ..extensions.templates import PLACEHOLDER, placeholder_keys
from ..project.locations import TextSource
from ..project.tree import Instance
from ..project.user_rules import UserRules
from ..schema import json_text
from .document import TextOrigin
from .sources import Sources

_MAX_DEPTH = 96
_MAX_REFERENCES = 4096
_MISSING = object()


@dataclass(frozen=True)
class Owner:
    """An extension at the place it is used. A one-off call has no instance."""

    extension: Extension
    instance: Instance | None = None
    user_rules: UserRules | None = None

    @property
    def address(self) -> str:
        """The prefix of skill addresses: ``robotics.arm`` or ``ext:research``."""
        return self.instance.address if self.instance else f"ext:{self.extension.id}"

    @property
    def origin(self) -> TextOrigin:
        """Identify a text contributed by this owner."""
        return TextOrigin(self.extension.ref, self.instance.address if self.instance else None)


@dataclass(frozen=True)
class Part:
    """One text fragment, or a selection of state parts to show in its place.

    ``template`` marks instruction texts whose placeholders are filled in; everything else is
    data and stays as written. ``entry`` gives the slot and section from an entry that also holds it.
    """

    name: str
    text: str = ""
    template: bool = False
    state_fields: tuple[str, ...] = ()
    entry: tuple[str, str] | None = None
    origin: TextOrigin | None = None


class _Expander:
    def __init__(self, owner: Owner, sources: Sources, where: str, replace: Mapping[str, dict],
                 user_replace: Mapping[str, dict], reject_hardlinks: bool = False, *, find: str | None = None) -> None:
        self.owner = owner
        self.sources = sources
        self.where = where
        self.replace = replace
        self.user_replace = user_replace
        self.reject_hardlinks = reject_hardlinks
        self.find = find
        self.uses: set[Literal["original", "replacement"]] = set()
        self.depth = 0
        self.visits = 0

    def section(self, extension: Extension, spec: dict, name: str, scopes: tuple[dict, ...], replacing: bool,
                ) -> list[Part]:
        if self.find is not None and "assemble" not in spec:
            return []
        instance = self.owner.instance
        origin = TextOrigin(extension.ref, instance.address if instance else None)
        if "text" in spec:
            return [Part(name, spec["text"], template=True, origin=origin)]
        if "file" in spec:
            text = extension.read(spec["file"], reject_hardlinks=self.reject_hardlinks)
            return [Part(name, text, template=True, origin=origin)]
        if "state_fields" in spec:
            return [Part(name, state_fields=tuple(spec["state_fields"]), origin=origin)]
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
            own = extension is self.owner.extension
            replaced = replacing and own and (name in self.replace or name in self.user_replace)
            if own and name == self.find:
                self.uses.add("replacement" if replaced else "original")
                return []
            if replaced:
                return self.replacement(name)
            if name in BUILTIN_PARTS:
                if self.find is not None:
                    return []
                text = self.sources.builtin(self.owner.instance, name)
                origin = TextOrigin(extension.ref, self.owner.origin.instance)
                return [Part(name, text, origin=origin)] if text else []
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
        """Put a replacement here. Inside it, names mean the original assemblies."""
        owner = self.owner
        label = f"{self.where} replace {name}"
        local = name in self.replace
        spec = self.replace[name] if local else self.user_replace[name]
        if self.find is not None:
            return self.section(owner.extension, spec, name, (), False)
        if local:
            if "file" in spec:
                assert owner.instance is not None
                text = self.sources.local_text(owner.instance, TextSource(file=spec["file"]), label)
                return [Part(name, text, template=True, origin=owner.origin)]
            return self.section(owner.extension, spec, name, (), False)
        assert owner.user_rules is not None
        origin = TextOrigin(owner.extension.ref)
        # Keep the replacement at the assembly's position and identify its source there.
        marker = Part(f"{name} source", f"*Replacement from the user rules for `{owner.extension.id}`.*", origin=origin)
        if "assemble" not in spec:
            source = TextSource(text=spec.get("text"), file=spec.get("file"))
            text = owner.user_rules.text(source, label)
            return [marker, Part(name, text, template=True, origin=origin)]
        return [marker, *self.section(owner.extension, spec, name, (), False)]


def expand(owner: Owner, sections: Sequence[dict], sources: Sources, *, where: str,
           replace: Mapping[str, dict] | None = None, user_replace: Mapping[str, dict] | None = None,
           reject_hardlinks: bool = False) -> list[Part]:
    """Expand normalized sections, preferring instance replacements over user replacements.

    Every use of the name by the extension itself is replaced. The inside of Core assemblies
    and references made by a replacement are expanded as declared by the extension.
    """
    expander = _Expander(owner, sources, where, replace or {}, user_replace or {}, reject_hardlinks)
    return [part for section in sections for part in expander.section(owner.extension, section, where, (), True)]


def assembly_use(owner: Owner, section: dict, sources: Sources, name: str, *, where: str,
                 replace: Mapping[str, dict], user_replace: Mapping[str, dict]) -> tuple[bool, bool]:
    """Return whether the original and the replacement of a name are reached, without reading their texts."""
    expander = _Expander(owner, sources, where, replace, user_replace, find=name)
    expander.section(owner.extension, section, where, (), True)
    return "original" in expander.uses, "replacement" in expander.uses


def render(part: Part, values: Mapping[str, Any], schema: Mapping[str, Any]) -> str:
    """Fill ``{{task.<field>}}`` in one pass; inserted values are never read as placeholders."""
    if not part.template or "{{" not in part.text:
        return part.text

    def substitute(match: re.Match[str]) -> str:
        path = match[1]
        value: Any = values
        for key in placeholder_keys(path, schema, part.name):
            value = value.get(key, _MISSING) if isinstance(value, Mapping) else _MISSING
        if value is _MISSING:
            return f"[{path} not supplied]"
        if isinstance(value, str) and not re.search(r"[\r\n`]", value):
            return value
        return json_text(value).replace("`", "\\u0060")

    return PLACEHOLDER.sub(substitute, part.text)
