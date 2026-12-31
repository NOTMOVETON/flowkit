"""Hand notes over from one instance to another with their ids, editions, texts and links."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from ..errors import KernelError
from ..io.files import read_bytes
from ..io.paths import contains, join
from ..project.mapfile import MAP_FILE
from ..project.tree import Instance
from . import archive
from .content import Content, anchored, remove_file, replace_files
from .map import Entry, InstanceMap, free_id
from .refs import parse_ref
from .relink import Rewriter
from .service import Storage

Name = tuple[str, str]  # address and note id


@dataclass(frozen=True)
class NoteMove:
    """A note of ``source`` that belongs to ``target`` from now on. Paths are relative to each instance."""

    source: Instance
    old_path: str
    target: Instance
    new_path: str


@dataclass(frozen=True)
class Transferred:
    """What was handed over: every note with its name before and after, and how many references follow it."""

    names: Mapping[Name, Name] = field(default_factory=dict)
    paths: Mapping[Name, str] = field(default_factory=dict)
    references: int = 0

    @property
    def renamed(self) -> dict[str, str]:
        """Return the ids that had to change because the new instance uses them already."""
        return {old: new for (_, old), (_, new) in self.names.items() if old != new}


@dataclass(frozen=True)
class _Renaming:
    """Corrects references after notes got other addresses or ids."""

    names: Mapping[Name, Name]

    def rewrite(self, references: Sequence[str], holder: str, before: str | None = None) -> tuple[list[str], int]:
        """Correct references written in the instance at ``holder``, or ``before`` if their note moves too."""
        written, changed = [], 0
        for text in references:
            ref = parse_ref(text)
            old = (ref.address or before or holder, ref.id)
            address, note = self.names.get(old, old)
            changed += (address, note) != old
            written.append(str(replace(ref, address=address, id=note).seen_from(holder)))
        return list(dict.fromkeys(written)), changed


def transfer(storage: Storage, moves: Sequence[NoteMove], rewriters: Sequence[Rewriter], *,
             folders: bool = False) -> Transferred:
    """Hand notes over and correct every reference to them in the project.

    The files are where they belong already. ``folders`` takes the descriptions of the folders along.
    The caller holds the project lock. All files are prepared before the first is written.
    """
    if not moves:
        return Transferred()
    names, paths, taken = {}, {}, {}
    for move in moves:
        entry = storage.maps.of(move.source).files[move.old_path]
        used = taken.setdefault(move.target.address, set(storage.maps.of(move.target).paths))
        name = _new_id(storage, move, entry, used)
        used.add(name)
        names[move.source.address, entry.id] = (move.target.address, name)
        paths[move.target.address, name] = move.new_path
    renaming = _Renaming(names)
    maps, references = _maps(storage, moves, renaming, folders)
    kept = [(move, storage.maps.of(move.source).files[move.old_path]) for move in moves]
    editions = _editions(storage, kept, names)
    written = {**editions, **{storage.root / join(storage.project.path_of(address), MAP_FILE):
                              content.render().encode("utf-8") for address, content in maps.items()}}
    for rewriter in rewriters:
        for item in rewriter(storage.project, renaming):
            written[item.file] = item.text.encode("utf-8")
            references += item.references
    copies = [storage.shadows.read(move.source.address, entry) for move, entry in kept]
    replace_files(storage.root, written)
    storage.maps.replaced(maps)
    for (move, entry), copy in zip(kept, copies):
        address, name = names[move.source.address, entry.id]
        if copy is not None:
            storage.shadows.store(address, name, Content(entry.digest, copy))
        storage.shadows.remove(move.source.address, entry.id)
        for file in archive.editions_of(storage, move.source, entry.id).values():
            remove_file(*anchored(storage.root, file))
    return Transferred(names, paths, references)


def _new_id(storage: Storage, move: NoteMove, entry: Entry, used: set[str]) -> str:
    """Keep the id unless the new instance has it, or still keeps old editions under it.

    A note that both maps have already keeps the id that the new instance gave it.
    """
    claimed = storage.maps.of(move.target).files.get(move.new_path)
    if claimed is not None:
        return claimed.id
    blocked = set(used)
    while True:
        name = free_id(entry.id, blocked)
        if not archive.last_edition(storage, move.target, name):
            return name
        blocked.add(name)


def _maps(storage: Storage, moves: Sequence[NoteMove], renaming: _Renaming,
          folders: bool) -> tuple[dict[str, InstanceMap], int]:
    """Return the maps that change and how many links in them were corrected."""
    maps, references = dict(storage.maps.all()), 0
    leaving = {(move.source.address, move.old_path): move for move in moves}
    for address, content in storage.maps.all().items():
        for path, entry in content.files.items():
            move = leaving.get((address, path))
            holder = move.target.address if move else address
            links = {relation: renaming.rewrite(targets, holder, address) for relation, targets in entry.links.items()}
            count = sum(number for _, number in links.values())
            if move is None and not count:
                continue
            references += count
            changed = replace(entry, links={relation: tuple(targets) for relation, (targets, _) in links.items()})
            if move is None:
                maps[address] = maps[address].with_file(path, changed)
                continue
            _, name = renaming.names[address, entry.id]
            maps[address] = maps[address].without_file(path)
            present = maps[holder].files.get(move.new_path)
            maps[holder] = maps[holder].with_file(move.new_path, _joined(present, replace(changed, id=name)))
        if folders:
            maps = _with_folders(maps, moves, address)
    return {address: content for address, content in maps.items() if content != storage.maps.all()[address]}, references


def _joined(present: Entry | None, arriving: Entry) -> Entry:
    """Join what two maps say about the same file. The later edition tells the registered text."""
    if present is None:
        return arriving
    links = {relation: tuple(dict.fromkeys((*present.links.get(relation, ()), *arriving.links.get(relation, ()))))
             for relation in {**present.links, **arriving.links}}
    later = arriving if arriving.edition > present.edition else present
    return replace(present, about=present.about or arriving.about, links=links, edition=later.edition,
                   digest=later.digest, on_change=present.on_change or arriving.on_change)


def _with_folders(maps: dict[str, InstanceMap], moves: Sequence[NoteMove], address: str) -> dict[str, InstanceMap]:
    """Hand the descriptions of folders over with the notes of the instance at ``address``."""
    pairs = {(move.source.path, move.target.path): move for move in moves if move.source.address == address}
    for (old, new), move in pairs.items():
        target = move.target.address
        for path, folder in maps[address].folders.items():
            whole = join(old, path)
            if whole == new or not contains(new, whole):
                continue
            inside = whole if new == "." else whole[len(new) + 1:]
            maps = {**maps, address: maps[address].without_folder(path),
                    target: maps[target].with_folder(inside, maps[target].folders.get(inside, folder))}
    return maps


def _editions(storage: Storage, kept: Sequence[tuple[NoteMove, Entry]],
              names: Mapping[Name, Name]) -> dict[Path, bytes]:
    """Read the archived editions of the notes and return them by the file they move to."""
    result = {}
    for move, entry in kept:
        _, name = names[move.source.address, entry.id]
        present = archive.editions_of(storage, move.target, name)
        for number, file in archive.editions_of(storage, move.source, entry.id).items():
            data = read_bytes(*anchored(storage.root, file))
            if number in present and read_bytes(*anchored(storage.root, present[number])) != data:
                raise KernelError("version_conflict", f"{move.source.address} and {move.target.address} both keep an "
                                  f"edition {number} of {move.new_path}, with different texts.", path=move.new_path)
            result[archive.edition_file(move.target, name, number, file.suffix)] = data
    return result
