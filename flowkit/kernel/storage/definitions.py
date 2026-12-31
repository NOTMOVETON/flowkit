"""Note types and relations available in an instance."""

from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Any, Iterator

from ..errors import KernelError
from ..extensions.model import CORE_ID, Extension
from ..project.tree import Instance, Project

INSTANCE_OWNER = "instance"


@dataclass(frozen=True)
class Relation:
    """A relation with the types it may join. Types are written ``owner.name``; ``None`` means any."""

    name: str
    owner: str
    description: str
    sources: tuple[str, ...] | None
    targets: tuple[str, ...] | None


def _type_owners(project: Project, instance: Instance) -> Iterator[tuple[str, Extension | None, dict[str, dict]]]:
    yield CORE_ID, project.core, project.core.manifest["types"]
    if instance.extension.id != CORE_ID:
        yield instance.extension.id, instance.extension, instance.extension.manifest["types"]
    yield INSTANCE_OWNER, None, dict(instance.config.types)


def types_of(project: Project, instance: Instance) -> list[dict[str, Any]]:
    """Describe the note types of Core, the extension and the instance itself."""
    result = []
    for owner, extension, types in _type_owners(project, instance):
        folder = extension.root if extension else instance.folder
        for name, node in types.items():
            item = {"name": name, "defined_by": owner,
                    **{key: node[key] for key in ("description", "when", "on_change") if key in node}}
            if "template" in node:
                item["template"] = os.path.abspath(folder / node["template"])
            result.append(item)
    return result


def _qualified(project: Project, instance: Instance, name: str) -> str:
    owner = next((owner for owner, _, types in _type_owners(project, instance) if name in types), INSTANCE_OWNER)
    return f"{owner}.{name}"


def known_type(project: Project, instance: Instance, name: str) -> str:
    """Require a type available in the instance and return its short name."""
    owner, _, short = name.rpartition(".")
    for declared_by, _, types in _type_owners(project, instance):
        if short in types and owner in ("", declared_by):
            return short
    raise KernelError("unknown_type", f"{instance.address} has no note type {name!r}.", type=name,
                      known=[item["name"] for item in types_of(project, instance)])


def _relations(extension: Extension) -> Iterator[Relation]:
    def qualify(names: list[str] | None) -> tuple[str, ...] | None:
        return None if names is None else tuple(
            name if "." in name else f"{extension.id}.{name}" for name in names)

    for name, node in extension.manifest["relations"].items():
        yield Relation(name, extension.id, node["description"], qualify(node.get("from")), qualify(node.get("to")))


def relations_of(project: Project, instance: Instance) -> list[Relation]:
    """Return the relations of Core and the extension of the instance."""
    extensions = {CORE_ID: project.core, instance.extension.id: instance.extension}
    return [relation for extension in extensions.values() for relation in _relations(extension)]


def check_relation(project: Project, name: str, source: tuple[Instance, str], target: tuple[Instance, str]) -> None:
    """Require that a relation joins two notes, each given by its instance and type.

    Core and the extensions of both instances may define it. When both extensions use the same
    name, one definition that fits is enough.
    """
    known = {(item.owner, item.name): item for instance, _ in (source, target)
             for item in relations_of(project, instance)}
    candidates = [item for item in known.values() if item.name == name]
    if not candidates:
        raise KernelError("unknown_relation", f"No relation {name!r} between {source[0].address} and "
                          f"{target[0].address}.", relation=name, known=sorted({item.name for item in known.values()}))
    types = [_qualified(project, instance, note_type) for instance, note_type in (source, target)]
    if not any((item.sources is None or types[0] in item.sources)
               and (item.targets is None or types[1] in item.targets) for item in candidates):
        raise KernelError("relation_mismatch", f"The relation {name} does not join {types[0]} to {types[1]}.",
                          relation=name, types={"from": types[0], "to": types[1]},
                          allowed=[{"from": item.sources or "any", "to": item.targets or "any"}
                                   for item in candidates])
