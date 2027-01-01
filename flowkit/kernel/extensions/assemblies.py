"""Named text parts: their written forms and the static check of their references."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterator

from ..errors import KernelError
from ..fields import is_name, mapping, name, string
from .model import CORE_ID, Extension

SELECTORS = frozenset({"text", "file", "assemble", "state_fields"})
# Parts the kernel supplies from the project and the instance when a context is built.
BUILTIN_PARTS = frozenset({
    "instance.metadata", "project.description", "project.instructions",
    "project.code", "project.docs", "project.rules",
})
_MAX_DEPTH = 96
_MAX_REFERENCES = 4096


def _reference(value: object, label: str) -> str:
    if isinstance(value, str) and (value in BUILTIN_PARTS or is_name(value.removeprefix(CORE_ID + "."))):
        return value
    raise KernelError("invalid_assembly", f"{value!r} in {label} is not an assembly name. "
                      "Write {text: ...} for literal text or a path ending in .md for a file.", field=label)


def parse_section(value: object, label: str) -> dict[str, Any]:
    """Expand the shorthand of a section into a mapping with exactly one selector.

    A string ending in ``.md`` is a file; another string or a list names assemblies. A mapping
    with ``assemble`` may define further assemblies visible only inside it.
    """
    if isinstance(value, str):
        value = {"file": value} if value.endswith(".md") else {"assemble": [value]}
    elif isinstance(value, list):
        value = {"assemble": value}
    if not isinstance(value, dict):
        raise KernelError("invalid_assembly", f"Expected a section in {label}.", field=label)
    selectors = set(SELECTORS & value.keys())
    if len(selectors) != 1:
        raise KernelError("invalid_assembly", f"Use exactly one of {', '.join(sorted(SELECTORS))} in {label}.",
                          field=label)
    selector = selectors.pop()
    content = value[selector]
    local = {key: item for key, item in value.items() if key != selector}
    if selector == "assemble":
        names = [content] if isinstance(content, str) else content
        if not isinstance(names, list) or not names:
            raise KernelError("invalid_assembly", f"assemble must list assembly names in {label}.", field=label)
        return {"assemble": [_reference(item, label) for item in names],
                **{name(key, f"{label} assembly"): parse_section(item, f"{label}.{key}")
                   for key, item in local.items()}}
    if local:
        raise KernelError("invalid_assembly", f"Unknown fields in {label}: {', '.join(sorted(local))}.", field=label)
    if selector == "state_fields":
        if (not isinstance(content, list) or not content or len(set(map(str, content))) != len(content)
                or any(not isinstance(item, str) or not is_name(item.partition(".")[0]) for item in content)):
            raise KernelError("invalid_assembly", f"state_fields must list different state parts in {label}.",
                              field=label)
        return {"state_fields": content}
    return {selector: string(content, label)}


@dataclass(frozen=True)
class Leaf:
    """One piece at the end of the references of a section.

    ``uses`` names the assemblies of the extension that lead to it, ``where`` the nearest reference
    of any owner. ``template`` tells that ``content`` is a text whose placeholders are filled, ``state``
    that it names a part of the state.
    """

    uses: tuple[str, ...]
    where: str
    content: str
    template: bool
    state: bool = False


class _Walk:
    """Follow every reference from one section of an extension."""

    def __init__(self, extension: Extension, core: Extension, label: str) -> None:
        self.extension = extension
        self.core = core
        self.label = label
        self.names: set[str] = set()
        self.stack: list[tuple[int, str]] = []
        self.uses: list[str] = []
        self.leaves: list[Leaf] = []
        self.visits = 0

    def fail(self, code: str, message: str, reference: str) -> KernelError:
        return KernelError(code, f"{self.label}: {message}", field=self.label, reference=reference,
                           extension=self.extension.ref)

    def leaf(self, content: str, *, template: bool, state: bool = False) -> None:
        where = self.stack[-1][1] if self.stack else self.label
        self.leaves.append(Leaf(tuple(self.uses), where, content, template, state))

    def section(self, owner: Extension, spec: dict, scopes: tuple[dict, ...]) -> None:
        if "text" in spec or "file" in spec:
            self.leaf(spec["text"] if "text" in spec else owner.read(spec["file"]), template=True)
        for item in spec.get("state_fields", ()):
            if item.partition(".")[0] not in owner.manifest["state"]:
                raise self.fail("invalid_assembly", f"unknown state part in {item!r}", item)
            self.leaf(f"state_fields {item}", template=False, state=True)
        if "assemble" in spec:
            local = {key: item for key, item in spec.items() if key != "assemble"}
            for reference in (*spec["assemble"], *local):
                self.reference(owner, reference, (local, *scopes))

    def reference(self, owner: Extension, reference: str, scopes: tuple[dict, ...]) -> None:
        self.visits += 1
        if self.visits > _MAX_REFERENCES or len(self.stack) >= _MAX_DEPTH:
            raise self.fail("assembly_limit", "too many or too deep assembly references", reference)
        own = owner is self.extension
        if own:
            self.names.add(reference)
        if reference in BUILTIN_PARTS:
            self.leaf(reference, template=False)
            return
        lookup = reference
        if reference.startswith(CORE_ID + "."):
            owner, scopes, lookup = self.core, (), reference[len(CORE_ID) + 1:]
        found = next((scope for scope in (*scopes, owner.manifest["assemblies"]) if lookup in scope), None)
        if found is None:
            raise self.fail("unknown_assembly", f"unknown assembly {reference!r}", reference)
        spec = found[lookup]
        if id(spec) in (key for key, _ in self.stack):
            chain = " -> ".join([*(label for _, label in self.stack), reference])
            raise self.fail("assembly_cycle", f"assemblies refer to each other: {chain}", reference)
        self.stack.append((id(spec), reference))
        if own:
            self.uses.append(reference)
        self.section(owner, spec, scopes)
        if own:
            self.uses.pop()
        self.stack.pop()


def used_assemblies(extension: Extension, section: dict, core: Extension, label: str) -> frozenset[str]:
    """Check a normalized section with everything it refers to and return the names it uses."""
    return frozenset(_walk(extension, section, core, label).names)


def section_leaves(extension: Extension, section: dict, core: Extension, label: str) -> list[Leaf]:
    """Check a normalized section with everything it refers to and return the texts it leads to.

    A text appears once for every reference to it.
    """
    return _walk(extension, section, core, label).leaves


def _walk(extension: Extension, section: dict, core: Extension, label: str) -> _Walk:
    walk = _Walk(extension, core, label)
    walk.section(extension, section, ())
    return walk


def sections(manifest: dict[str, Any]) -> Iterator[tuple[str, dict]]:
    """Yield every section of a normalized manifest with its place."""
    for key, section in mapping(manifest["assemblies"], "assemblies").items():
        yield f"assembly {key}", section
    if "entry" in manifest:
        yield "entry", manifest["entry"]
    for key, skill in manifest["skills"].items():
        yield f"skill {key} instructions", skill["instructions"]
        if "delegation" in skill:
            yield f"skill {key} delegation", skill["delegation"]["context"]
        for alias, route in skill["use"].items():
            if "instructions" in route:
                yield f"skill {key} use {alias} instructions", route["instructions"]
            if "assemble" in route:
                yield f"skill {key} use {alias}", {"assemble": route["assemble"]}
