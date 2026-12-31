"""Resolve references, change links between notes and collect them across the project."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Iterator, Sequence

from ..errors import KernelError
from ..io.paths import join
from ..project.tree import Instance
from . import archive
from .definitions import check_relation
from .map import Entry
from .refs import Ref, parse_ref
from .service import Change, Dependent, Event, Storage


_MAX_NAMED = 10


@dataclass(frozen=True)
class Target:
    """The note a reference names. ``archived`` is the copy of an edition pinned by ``ref``."""

    ref: Ref
    instance: Instance
    path: str
    entry: Entry
    archived: Path | None = None


@dataclass(frozen=True)
class Edge:
    """One link of the project. ``ref`` always has an address."""

    address: str
    path: str
    entry: Entry
    relation: str
    ref: Ref


def owner_of(storage: Storage, acting: Instance, ref: Ref) -> Instance:
    """Return the instance a reference points into, if it is visible from the acting one."""
    if ref.address is None or ref.address == acting.address:
        return acting
    owner = storage.project.instance(ref.address)
    if not storage.project.visible(acting, owner.extension.id):
        raise KernelError("not_visible", f"The extension {owner.extension.id} of {owner.address} is not visible from "
                          f"{acting.address}.", address=owner.address, extension=owner.extension.id,
                          acting=acting.address)
    return owner


def resolve(storage: Storage, acting: Instance, ref: Ref) -> Target:
    """Find the note a reference names as seen from the acting instance.

    For ``@N`` the text of that edition must be available: archived, or the current one.
    """
    owner = owner_of(storage, acting, ref)
    content = storage.maps.of(owner)
    path = content.paths.get(ref.id)
    if path is None:
        raise KernelError("unknown_note", f"{owner.address} has no note with the id {ref.id!r}.", reference=str(ref),
                          address=owner.address)
    entry = content.files[path]
    kept = archive.find_edition(storage, owner, ref.id, ref.edition) if ref.edition else None
    if ref.edition and kept is None:
        if ref.edition != entry.edition or archive.registered_text(storage, owner, path, entry) is None:
            raise archive.unavailable(ref, entry.edition)
    return Target(ref, owner, path, entry, kept)


def edges(storage: Storage) -> Iterator[Edge]:
    """Go through every link in all maps of the project."""
    for address, content in storage.maps.all().items():
        for path, entry in content.files.items():
            for relation, targets in entry.links.items():
                for text in targets:
                    ref = parse_ref(text)
                    yield Edge(address, path, entry, relation, replace(ref, address=ref.address or address))


def incoming(storage: Storage, address: str, note_id: str) -> list[Edge]:
    """Collect the links that lead to a note from anywhere in the project."""
    return [edge for edge in edges(storage) if (edge.ref.address, edge.ref.id) == (address, note_id)]


def dependents(storage: Storage, address: str, note_id: str) -> tuple[Dependent, ...]:
    """Collect the notes that rely on a note, with the edition they pinned."""
    folders = {owner: path for path, owner in storage.project.addresses.items()}
    return tuple(Dependent(edge.address, folders[edge.address], edge.path, edge.entry.id, edge.relation,
                           edge.ref.edition)
                 for edge in incoming(storage, address, note_id))


def users_of(storage: Storage, address: str, note_id: str) -> list[str]:
    """Name everything else that refers to a note: notes, works and closed works."""
    users = [f"{Ref(edge.entry.id, edge.address).seen_from(address)} ({edge.relation})"
             for edge in incoming(storage, address, note_id) if (edge.address, edge.entry.id) != (address, note_id)]
    users += [held.holder for held in storage.held_refs()
              if (held.ref.address or held.address, held.ref.id) == (address, note_id)]
    return list(dict.fromkeys(users))


def named(users: Sequence[str]) -> str:
    """Write a few names out and count the rest."""
    more = f" and {len(users) - _MAX_NAMED} more" if len(users) > _MAX_NAMED else ""
    return ", ".join(users[:_MAX_NAMED]) + more


def change_of(storage: Storage, instance: Instance, event: Event, path: str, entry: Entry,
              previous: Entry | None = None, previous_path: str | None = None, before: bytes | None = None) -> Change:
    """Describe a change that is already in the maps, together with the notes that rely on the note."""
    return Change(event, instance, path, entry, previous, previous_path,
                  dependents(storage, instance.address, entry.id), storage.maps.of(instance), before)


@dataclass(frozen=True)
class Linked:
    """What :func:`link` or :func:`unlink` did. ``editions`` were archived or deleted."""

    path: str
    entry: Entry
    refs: tuple[str, ...]
    editions: tuple[str, ...]


def link(storage: Storage, acting: Instance, note: str, relation: str, targets: Sequence[str]) -> Linked:
    """Add links from a note of the acting instance. All targets are checked before anything changes."""
    content = storage.maps.of(acting)
    path = content.locate(note)
    entry = content.files[path]
    present = entry.links.get(relation, ())
    found = []
    for ref in dict.fromkeys(parse_ref(target).seen_from(acting.address) for target in targets):
        target = resolve(storage, acting, ref)
        if (target.instance.address, target.entry.id) == (acting.address, entry.id):
            raise KernelError("invalid_request", f"{entry.id} cannot link to itself.", reference=str(ref))
        check_relation(storage.project, relation, (acting, entry.type), (target.instance, target.entry.type))
        if str(ref) not in present:
            found.append(target)
    kept = tuple(str(target.ref) for target in found if target.ref.edition and archive.pin(
        storage, target.instance, target.path, target.entry, target.ref.edition))
    added = tuple(str(target.ref) for target in found)
    if added:
        entry = replace(entry, links={**entry.links, relation: (*present, *added)})
        storage.maps.save(acting, content.with_file(path, entry))
    return Linked(path, entry, added, kept)


def unlink(storage: Storage, acting: Instance, note: str, relation: str, targets: Sequence[str]) -> Linked:
    """Remove links of a note. The targets need not exist any more, but the links must."""
    content = storage.maps.of(acting)
    path = content.locate(note)
    entry = content.files[path]
    present = entry.links.get(relation, ())
    refs = tuple(dict.fromkeys(parse_ref(target).seen_from(acting.address) for target in targets))
    unknown = [str(ref) for ref in refs if str(ref) not in present]
    if unknown:
        raise KernelError("unknown_link", f"{entry.id} has no link {relation} to {', '.join(unknown)}.",
                          relation=relation, targets=unknown,
                          links={key: list(value) for key, value in entry.links.items()})
    removed = tuple(str(ref) for ref in refs)
    left = tuple(text for text in present if text not in removed)
    links = {key: left if key == relation else value for key, value in entry.links.items()}
    entry = replace(entry, links={key: value for key, value in links.items() if value})
    storage.maps.save(acting, content.with_file(path, entry))
    return Linked(path, entry, removed, tuple(archive.release(storage, acting.address, refs)))


def links_of(storage: Storage, acting: Instance, ref: Ref) -> dict[str, Any]:
    """Describe the outgoing and incoming links of a note.

    Notes in instances that are not visible are named without saying what they are about.
    """
    target = resolve(storage, acting, ref)
    owner = target.instance.address
    outgoing = [_end(storage, acting, relation, replace(end, address=end.address or owner))
                for relation, texts in target.entry.links.items() for end in map(parse_ref, texts)]
    arriving = [{**_end(storage, acting, edge.relation, Ref(edge.entry.id, edge.address)),
                 **({"pinned": edge.ref.edition} if edge.ref.edition else {})}
                for edge in incoming(storage, owner, target.entry.id)]
    return {"note": str(Ref(target.entry.id, owner).seen_from(acting.address)), "outgoing": outgoing,
            "incoming": arriving}


def _end(storage: Storage, acting: Instance, relation: str, ref: Ref) -> dict[str, Any]:
    node: dict[str, Any] = {"relation": relation, "note": str(ref.seen_from(acting.address))}
    try:
        target = resolve(storage, acting, ref)
    except KernelError as exc:
        return {**node, "problem": exc.code}
    about = {"about": target.entry.about} if target.entry.about else {}
    return {**node, "type": target.entry.type, **about, "path": join(target.instance.path, target.path)}
