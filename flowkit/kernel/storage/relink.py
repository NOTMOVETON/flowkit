"""Stored references after the address of an instance changed: find, count and rewrite them."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Mapping, Sequence

from ..errors import KernelError
from ..fields import is_local_name
from ..io.paths import join
from ..project.mapfile import MAP_FILE
from ..project.tree import Instance, Project
from .content import replace_files
from .links import edges, resolve
from .map import Entry
from .refs import Ref, parse_ref
from .service import HeldRef, Storage


@dataclass(frozen=True)
class Readdress:
    """An instance that had the address ``old`` and has the address ``new`` now."""

    old: str
    new: str

    def rewrite(self, references: Sequence[str], holder: str) -> tuple[list[str], int]:
        """Correct references written in the instance at ``holder``. Return them and how many changed."""
        parsed = [parse_ref(text) for text in references]
        changed = sum(ref.address == self.old for ref in parsed)
        moved = [replace(ref, address=self.new).seen_from(holder) if ref.address == self.old else ref
                 for ref in parsed]
        return list(dict.fromkeys(map(str, moved))), changed


@dataclass(frozen=True)
class Rewritten:
    """The new text of one file and how many references in it were corrected."""

    instance: str
    kind: str
    file: Path
    text: str
    references: int


# Lets another area correct the references it keeps in files of its own.
Rewriter = Callable[[Project, Readdress], Iterable[Rewritten]]


def relink(storage: Storage, old: str, new: str, rewriters: Sequence[Rewriter]) -> dict[str, Any]:
    """Rewrite every stored reference to ``old`` so that it leads to ``new``.

    The caller holds the project lock. All files are read and prepared before the first is written.
    """
    connected = storage.project.addresses.values()
    if not all(is_local_name(part) for part in old.split(".")):
        raise KernelError("invalid_address", f"Expected dotted names, not {old!r}.", address=old)
    if old in connected:
        raise KernelError("invalid_request", f"{old} still is the address of an instance, so references to it are "
                          "not lost.", address=old)
    storage.project.path_of(new)
    if storage.maps.errors:
        raise next(iter(storage.maps.errors.values()))
    change = Readdress(old, new)
    files = [*_maps(storage, change), *(item for rewriter in rewriters for item in rewriter(storage.project, change))]
    replace_files(storage.root, {item.file: item.text.encode("utf-8") for item in files})
    after = Storage(storage.project, reference_sources=storage.reference_sources)
    unresolved = _unresolved(after, new)
    return {"from": old, "to": new, "references": sum(item.references for item in files),
            "changed": [{"instance": item.instance, "kind": item.kind, "file": str(item.file),
                         "references": item.references} for item in files],
            **({"unresolved": unresolved} if unresolved else {}),
            # What a broken instance keeps in its state cannot be read without its extension.
            **({"not_checked": sorted(storage.project.broken)} if storage.project.broken else {})}


def _maps(storage: Storage, change: Readdress) -> Iterator[Rewritten]:
    folders = {address: path for path, address in storage.project.addresses.items()}
    for address, content in storage.maps.all().items():
        changed, count = content, 0
        for path, entry in content.files.items():
            corrected, found = _entry(entry, change, address)
            if found:
                changed, count = changed.with_file(path, corrected), count + found
        if count:
            yield Rewritten(address, "links", storage.root / join(folders[address], MAP_FILE), changed.render(), count)


def _entry(entry: Entry, change: Readdress, holder: str) -> tuple[Entry, int]:
    done = {relation: change.rewrite(targets, holder) for relation, targets in entry.links.items()}
    return (replace(entry, links={relation: tuple(targets) for relation, (targets, _) in done.items()}),
            sum(count for _, count in done.values()))


def _held(storage: Storage) -> list[HeldRef]:
    """Return references outside maps; none when a store cannot be read, which its own commands report."""
    try:
        return storage.held_refs()
    except KernelError:
        return []


def _references(storage: Storage) -> Iterator[tuple[str, Ref]]:
    """Go through all stored references with the address each is written in; every one has an address."""
    for edge in edges(storage):
        yield edge.address, edge.ref
    for held in _held(storage):
        yield held.address, replace(held.ref, address=held.ref.address or held.address)


def count_references(storage: Storage, addresses: Iterable[str]) -> dict[str, int]:
    """Count the stored references to each address."""
    found = Counter(ref.address for _, ref in _references(storage))
    return {address: found[address] for address in addresses}


def _unresolved(storage: Storage, address: str) -> list[dict[str, str]]:
    """List references that still lead to no note although their address is right."""
    owner = storage.project.instances.get(address)
    result = []
    for ref in dict.fromkeys(ref for _, ref in _references(storage) if ref.address == address):
        try:
            if owner is not None:
                resolve(storage, owner, ref)
        except KernelError as exc:
            result.append({"reference": str(ref), "reason": exc.code})
    return result


def lost_addresses(storage: Storage, instance: Instance) -> list[dict[str, Any]]:
    """Group the references of an instance that lead to addresses nobody has any more.

    ``relink`` is the command that corrects them, given when only one instance can be meant.
    """
    connected = set(storage.project.addresses.values())
    kinds = (("links", (edge.ref for edge in edges(storage) if edge.address == instance.address)),
             ("materials", (held.ref for held in _held(storage) if held.address == instance.address)))
    counts: dict[str, Counter[str]] = {}
    notes: dict[str, set[str]] = {}
    for kind, refs in kinds:
        for ref in refs:
            if ref.address is not None and ref.address not in connected:
                counts.setdefault(ref.address, Counter())[kind] += 1
                notes.setdefault(ref.address, set()).add(ref.id)
    result = []
    for address, found in sorted(counts.items()):
        now = _successors(storage, instance, address, notes[address])
        result.append({"address": address, **found, **({"relink": f"relink {address} {now[0]}"} if len(now) == 1
                                                       else {})})
    return result


def _successors(storage: Storage, instance: Instance, address: str, notes: Iterable[str]) -> list[str]:
    """Return the instances that hold one of the notes and may have had the address.

    An address changes when an instance around it is connected, disconnected or renamed, which keeps
    the last name, or else when the instance itself is renamed, which keeps everything before it.
    """
    maps: Mapping[str, Any] = storage.maps.all()
    holders = [other for other in storage.project.addresses.values()
               if other != instance.address and other in maps and any(note in maps[other].paths for note in notes)]
    outer, _, own = address.rpartition(".")
    same_name = [other for other in holders if other.rpartition(".")[2] == own]
    return same_name or [other for other in holders if other.rpartition(".")[0] == outer]
