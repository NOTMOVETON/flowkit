"""Editions of notes kept for pinned references: ``<archive>/editions/<id>/<N><ext>``."""

from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Iterable, Iterator

from ..errors import KernelError
from ..io.content import read_content, remove_file
from ..io.files import list_entries, write_bytes
from ..io.paths import anchored, join
from ..project.tree import Instance
from .map import Entry
from .refs import Ref, parse_ref

if TYPE_CHECKING:
    from .service import Storage

EDITIONS = "editions"
Pin = tuple[str, str, int]  # address, note id, edition


def _folder(instance: Instance, note_id: str = "") -> Path:
    return instance.places["archive"] / EDITIONS / note_id


def editions_of(storage: Storage, instance: Instance, note_id: str) -> dict[int, Path]:
    """Return the archived files of a note by edition."""
    folder = _folder(instance, note_id)
    names = list_entries(*anchored(storage.root, folder))
    numbered = {name: name.partition(".")[0] for name in names}
    return {int(number): folder / name for name, number in numbered.items() if number.isascii() and number.isdigit()}


def edition_file(instance: Instance, note_id: str, edition: int, suffix: str) -> Path:
    """Return where an edition of a note is kept."""
    return _folder(instance, note_id) / f"{edition}{suffix}"


def last_edition(storage: Storage, instance: Instance, note_id: str) -> int:
    """Return the highest archived edition of an id, or 0."""
    return max(editions_of(storage, instance, note_id), default=0)


def archived(storage: Storage, instance: Instance) -> Iterator[tuple[str, int, Path]]:
    """List every archived edition of an instance as id, number and file."""
    for note_id in list_entries(*anchored(storage.root, _folder(instance))):
        if (_folder(instance, note_id)).is_dir():
            for number, path in sorted(editions_of(storage, instance, note_id).items()):
                yield note_id, number, path


def find_edition(storage: Storage, instance: Instance, note_id: str, edition: int) -> Path | None:
    """Return the archived file of an edition."""
    return editions_of(storage, instance, note_id).get(edition)


def unavailable(ref: Ref, current: int | None) -> KernelError:
    """Build the error for an edition whose text is not kept."""
    return KernelError("edition_unavailable", f"The text of {ref} is not kept. Only the current edition of a note "
                       "can be pinned.", reference=str(ref), current=current)


def registered_text(storage: Storage, instance: Instance, path: str, entry: Entry) -> bytes | None:
    """Return the text of the current edition: the file itself, or its copy if the file was edited."""
    found = read_content(storage.root, join(instance.path, path))
    if found is not None and found.digest == entry.digest and found.data is not None:
        return found.data
    return storage.shadows.read(instance.address, entry)


def pin(storage: Storage, instance: Instance, path: str, entry: Entry, edition: int) -> bool:
    """Keep the text of an edition because something refers to it. Return whether a copy was made.

    ``instance`` owns the note. The caller records the pinned reference under the same lock.
    """
    if find_edition(storage, instance, entry.id, edition) is not None:
        return False
    data = registered_text(storage, instance, path, entry) if edition == entry.edition else None
    if data is None:
        raise unavailable(Ref(entry.id, instance.address, edition), entry.edition)
    target = edition_file(instance, entry.id, edition, PurePosixPath(path).suffix)
    write_bytes(*anchored(storage.root, target), data)
    return True


def pins(storage: Storage) -> set[Pin]:
    """Collect every pinned edition in the maps of the project and in other stores."""
    written = [(address, parse_ref(text)) for address, content in storage.maps.all().items()
               for entry in content.files.values() for targets in entry.links.values() for text in targets]
    written += [(held.address, held.ref) for held in storage.held_refs()]
    return {(ref.address or address, ref.id, ref.edition) for address, ref in written if ref.edition}


def unpinned(storage: Storage, editions: Iterable[Pin]) -> set[Pin]:
    """Return the editions nothing refers to; none while a map or another store cannot be read."""
    if storage.maps.errors:
        return set()
    try:
        return set(editions) - pins(storage)
    except KernelError:
        return set()


def release(storage: Storage, address: str, refs: Iterable[Ref]) -> list[str]:
    """Delete archived editions that lost their last pin and return their references.

    ``refs`` were removed from the instance at ``address``. Nothing is deleted while a map or
    another store of the project cannot be read, because it may still pin the edition.
    """
    candidates = {(ref.address or address, ref.id, ref.edition) for ref in refs if ref.edition}
    if not candidates:
        return []
    released = []
    for owner, note_id, edition in sorted(unpinned(storage, candidates)):
        instance = storage.project.instances.get(owner)
        path = find_edition(storage, instance, note_id, edition) if instance else None
        if path is not None:
            remove_file(*anchored(storage.root, path))
            released.append(str(Ref(note_id, owner, edition).seen_from(address)))
    return released
