"""The note references that state keeps, for the storage area: listing and correcting them."""

from __future__ import annotations

from functools import partial
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Iterator, Mapping, Sequence

from ..errors import KernelError
from ..io import yaml
from ..io.files import list_entries, read_yaml
from ..io.paths import anchored
from ..project.instance import load_instance
from ..project.tree import BrokenInstance
from ..storage.api import Correction, HeldRef, Rewritten, Unread, parse_ref
from .closing import read_archive
from .parts import Kind, Part, parts_of
from .work_rules import Works, works_file

if TYPE_CHECKING:
    from .service import State

_CLOSED = "closed"


def held_refs(state: State) -> Iterator[HeldRef | Unread]:
    """List the notes that records refer to, and the files that cannot be read. Closed works pin editions."""
    for part, kind in _holding(state):
        yield from _listed(state, part.instance.address, part.file, _name(kind), kind, lambda: _records(
            kind, state.read(part)))
    for address, file, read, kind in _archives(state):
        yield from _listed(state, address, file, f"{_CLOSED} {_name(kind)}", kind, read)


def _listed(state: State, address: str, file: Path, label: str, kind: Kind,
            read: Callable[[], Works]) -> Iterator[HeldRef | Unread]:
    try:
        records = read()
    except KernelError as exc:
        yield Unread(address, exc, os.path.relpath(file, state.storage.root))
    else:
        yield from _refs(address, label, records, kind.references)


def rewrite_refs(state: State, change: Correction) -> Iterator[Rewritten]:
    """Correct the references of records, also of closed works, after an address or an id changed."""
    for part, kind in _holding(state):
        records, count = _corrected(_records(kind, state.read(part)), change, part.instance.address, kind.references)
        if count:
            content = records if kind.record else records[""]
            yield Rewritten(part.instance.address, part.name, part.file, state.text(part, content), count)
    for address, file, read, kind in _archives(state):
        works, count = _corrected(read(), change, address, kind.references)
        if count:
            yield Rewritten(address, f"{_CLOSED} {file.stem}", file, yaml.dump(works_file(works)), count)


def _holding(state: State) -> Iterator[tuple[Part, Kind]]:
    """List the parts that refer to notes, also those switched off, because their files remain."""
    for instance in state.storage.project.instances.values():
        for part in parts_of(instance, disabled=True).values():
            if state.kinds[part.kind].references:
                yield part, state.kinds[part.kind]


def _archives(state: State) -> Iterator[tuple[str, Path, Callable[[], Works], Kind]]:
    """List the files of closed works of every instance, working or broken, by address, and how each is read."""
    project = state.storage.project
    for instance in project.instances.values():
        for part in state.works_parts(instance, disabled=True):
            yield instance.address, state.closed_file(part), partial(state.closed, part), state.kinds[part.kind]
    for broken in project.broken.values():
        try:
            files = list(_broken_archives(state, broken))
        except KernelError:
            continue  # Whoever needs all references names every broken instance anyway.
        for file, kind in files:
            yield broken.address, file, partial(read_archive, project.root, file), kind


def _broken_archives(state: State, broken: BrokenInstance) -> Iterator[tuple[Path, Kind]]:
    """Find the files of closed works of an instance whose extension is not known now.

    A file with the usual name of a kind counts even when it is damaged, any other by its content.
    """
    root = state.storage.root
    try:
        place = load_instance(root, broken.path).places["archive"]
    except KernelError:
        place = "archive"
    folder = Path(os.path.abspath(root / broken.path / place))
    kinds = [kind for kind in state.kinds.values() if kind.closes]
    for name in list_entries(*anchored(root, folder)):
        if name.endswith(".yaml"):
            kind = next((kind for kind in kinds if name == kind.form.file or _recognized(kind, folder, name)), None)
            if kind is not None:
                yield folder / name, kind


def _recognized(kind: Kind, folder: Path, name: str) -> bool:
    try:
        return kind.merging.recognizes(read_yaml(*anchored(folder, folder / name)))
    except KernelError:
        return False


def _name(kind: Kind) -> str:
    return kind.record or "document"


def _records(kind: Kind, content: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return the records of a part; a document is one record without a name."""
    return content if kind.record else {"": content}


def _corrected(records: Mapping[str, dict[str, Any]], change: Correction, address: str,
               names: Sequence[str]) -> tuple[dict[str, dict[str, Any]], int]:
    result, total = dict(records), 0
    for record in records:
        for name in names:
            refs, count = change.rewrite(result[record].get(name, ()), address)
            if count:
                result[record], total = {**result[record], name: refs}, total + count
    return result, total


def _refs(address: str, kind: str, records: Mapping[str, dict[str, Any]], names: Sequence[str]) -> Iterator[HeldRef]:
    for record, fields in records.items():
        for text in (text for name in names for text in fields.get(name, ())):
            yield HeldRef(address, parse_ref(text), f"{kind} {address}: {record}" if record else f"{kind} {address}")
