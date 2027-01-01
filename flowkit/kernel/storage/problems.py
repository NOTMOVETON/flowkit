"""Find disorder in the notes of an instance: lost links, files and descriptions."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Iterable, Mapping

from ..errors import KernelError
from ..extensions.checks import RuleInputChecks
from ..project.tree import Instance
from . import archive
from .check import compare
from .crossing import claims
from .definitions import check_relation, known_type
from .links import edges, resolve
from .map import InstanceMap
from .prose_index import ProseIndex
from .refs import Ref, parse_ref
from .relink import lost_addresses

if TYPE_CHECKING:
    from .service import Storage


def problems(storage: Storage, instances: Iterable[Instance]) -> dict[str, dict[str, Any] | KernelError]:
    """List the problems of instances by address and kind, or say why one cannot be looked at."""
    index = ProseIndex(storage)
    rule_checks = RuleInputChecks(storage.project.core)
    found: dict[str, dict[str, Any] | KernelError] = {}
    for instance in instances:
        try:
            found[instance.address] = _problems_of(storage, instance, index, rule_checks)
        except KernelError as exc:
            found[instance.address] = exc
    return found


def _problems_of(storage: Storage, instance: Instance, index: ProseIndex,
                 rule_checks: RuleInputChecks) -> dict[str, Any]:
    """List the problems of one instance by kind; kinds without problems are left out."""
    content = storage.maps.of(instance)
    checked = compare(storage, instance, content)
    prose = {note.entry.id: index.report(instance, note.path, boundaries=True) for note in index.notes
             if note.address == instance.address}
    found: dict[str, Any] = {
        "lost_addresses": lost_addresses(storage, instance),
        "dangling_links": _dangling(storage, instance),
        "unknown_types": _unknown_types(storage, instance),
        "invalid_rules": _invalid_rules(instance, content, rule_checks),
        "unfit_links": _unfit(storage, instance),
        "dead_materials": _dead_materials(storage, instance),
        "broken_prose": _by_note(prose, "broken_prose"),
        "unlinked_prose": _by_note(prose, "unlinked_prose"),
        "isolated": _isolated(storage, instance, index),
        "changed": list(checked.changed),
        "missing": list(checked.missing),
        "moved": [{"id": move.id, "previous_path": move.old, "path": move.new} for move in checked.moved],
        "unregistered": list(checked.new),
        "other_unregistered": checked.other,
        "undescribed_folders": sorted(
            {path.rpartition("/")[0] for path in (*checked.unchanged, *checked.changed, *checked.new)}
            - {"", *content.folders}),
        "unpinned_editions": _unpinned(storage, instance),
        "claimed_twice": claims(storage, instance.address),
    }
    return {kind: items for kind, items in found.items() if items}


def _by_note(prose: dict[str, dict[str, list[dict[str, Any]]]], kind: str) -> list[dict[str, Any]]:
    return [{"note": note_id, **item} for note_id, report in prose.items() for item in report.get(kind, ())]


def _dangling(storage: Storage, instance: Instance) -> list[dict[str, Any]]:
    result = []
    for entry in storage.maps.of(instance).files.values():
        for relation, targets in entry.links.items():
            for text in targets:
                try:
                    resolve(storage, instance, parse_ref(text))
                except KernelError as exc:
                    result.append({"note": entry.id, "relation": relation, "target": text, "reason": exc.code})
    return result


def _unknown_types(storage: Storage, instance: Instance) -> list[dict[str, str]]:
    """List notes whose type neither Core nor the extension nor the instance defines (any more)."""
    result = []
    for entry in storage.maps.of(instance).files.values():
        try:
            known_type(storage.project, instance, entry.type)
        except KernelError:
            result.append({"note": entry.id, "type": entry.type})
    return result


def _invalid_rules(instance: Instance, content: InstanceMap, checks: RuleInputChecks) -> list[dict[str, Any]]:
    """Find rules in the map that name missing or incompatible operations."""
    result = []
    extension = instance.extension
    for kind, entries in (("note", content.files), ("folder", content.folders)):
        for path, entry in entries.items():
            rule = entry.on_change
            if not isinstance(rule, Mapping) or "operation" not in rule:
                continue
            operation = rule["operation"]
            place = {"kind": kind, "path": path, "operation": operation}
            if operation not in extension.operations:
                result.append({**place, "reason": "unknown_operation"})
            elif problem := checks.problem(extension, operation):
                message, fields = problem
                result.append({**place, "reason": "incompatible_inputs", "message": message, "fields": fields})
    return result


def _unfit(storage: Storage, instance: Instance) -> list[dict[str, Any]]:
    """List links to existing notes that ``link`` would refuse now, for the relation or for the types of the notes."""
    result = []
    for entry in storage.maps.of(instance).files.values():
        for relation, targets in entry.links.items():
            for text in targets:
                try:
                    target = resolve(storage, instance, parse_ref(text))
                except KernelError:
                    continue  # A dangling link.
                try:
                    check_relation(storage.project, relation, (instance, entry.type),
                                   (target.instance, target.entry.type))
                except KernelError as exc:
                    result.append({"note": entry.id, "relation": relation, "target": text, "reason": exc.code})
    return result


def _dead_materials(storage: Storage, instance: Instance) -> list[dict[str, str]]:
    """List materials of live and closed works that lead to no note or edition."""
    result = []
    for held in storage.held_refs():
        if held.address == instance.address:
            try:
                resolve(storage, instance, held.ref)
            except KernelError as exc:
                result.append({"work": held.holder, "material": str(held.ref), "reason": exc.code})
    return result


def _isolated(storage: Storage, instance: Instance, index: ProseIndex) -> list[str]:
    """List notes that no link of a map leaves or reaches."""
    linked = {end for edge in edges(storage)
              for end in ((edge.address, edge.entry.id), (edge.ref.address, edge.ref.id))}
    notes = [note for note in index.notes if note.address == instance.address]
    return [note.entry.id for note in notes if (note.address, note.entry.id) not in linked]


def _unpinned(storage: Storage, instance: Instance) -> list[dict[str, Any]]:
    """List archived editions without a pin."""
    kept = {(instance.address, note_id, number): path
            for note_id, number, path in archive.archived(storage, instance)}
    free = archive.unpinned(storage, kept)
    return [{"edition": str(Ref(note_id, edition=number)), "file": str(path)}
            for (address, note_id, number), path in kept.items() if (address, note_id, number) in free]
