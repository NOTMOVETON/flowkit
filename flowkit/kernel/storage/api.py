"""The public side of the storage area: its data and the service that other areas call.

Other areas import only this module and get a :class:`StorageService` from
``kernel.open_storage``. Another implementation takes the place of the default one as
``kernel.services.storage``.
"""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType
from typing import Any, Collection, Iterable, Iterator, Mapping, Protocol, Sequence

from ..errors import KernelError
from ..io.kept import Kept
from ..project.tree import Instance, Project
from .definitions import known_type
from .map import Entry, Folder, InstanceMap, parse_map
from .model import (
    Change, Check, Correction, Dependent, Edge, FileState, Forgotten, HeldRef, Linked, MapObserver, Move, Name, NoteMove,
    Observer, Origin, ReferenceSource, Registered, Relation, RenameObserver, Rewriter, Rewritten, Target, Transferred,
    Unread,
)
from .refs import Ref, parse_ref

__all__ = ["Change", "Check", "Correction", "Dependent", "Edge", "Entry", "FileState", "Folder", "Forgotten",
           "HeldRef", "InstanceMap", "Linked", "MapObserver", "Maps", "Move", "Name", "NoteMove", "Observer",
           "Origin", "Ref", "ReferenceSource", "Registered", "Relation", "RenameObserver", "Rewriter", "Rewritten",
           "StorageFactory", "StorageService", "Target", "Transferred", "Unread", "known_type", "parse_map",
           "parse_ref"]


class Maps(Protocol):
    """The maps of a project as they were when first asked for."""

    def of(self, instance: Instance) -> InstanceMap:
        """Return the map of one instance; one that was never written is empty."""

    def all(self) -> Mapping[str, InstanceMap]:
        """Return every readable map by address, also those of broken instances."""

    @property
    def errors(self) -> Mapping[str, KernelError]:
        """Return why some maps could not be read, by address."""


class StorageService(Protocol):
    """The notes of a project during one command.

    Whoever writes creates the service and uses it inside the project lock, and calls
    :meth:`publish` after releasing it. Paths of notes are relative to their instance. ``acting``
    is the instance a reference is written in or looked at from.
    """

    @property
    def project(self) -> Project:
        """The project the notes belong to."""

    @property
    def root(self) -> Path:
        """The project root."""

    @property
    def maps(self) -> Maps:
        """The maps, for reading."""

    # References and links.

    def owner_of(self, acting: Instance, ref: Ref) -> Instance:
        """Return the instance a reference points into, if it is visible from the acting one."""

    def resolve(self, acting: Instance, ref: Ref) -> Target:
        """Find the note a reference names. For ``@N`` the text of that edition must be available."""

    def edges(self) -> Iterator[Edge]:
        """Go through every link in all maps of the project."""

    def links_of(self, acting: Instance, ref: Ref) -> dict[str, Any]:
        """Describe the outgoing and incoming links of a note."""

    def link(self, acting: Instance, note: str, relation: str, targets: Sequence[str]) -> Linked:
        """Add links from a note of the acting instance, all or none."""

    def unlink(self, acting: Instance, note: str, relation: str, targets: Sequence[str]) -> Linked:
        """Remove links of a note. The targets need not exist any more, but the links must."""

    def pin(self, target: Target) -> bool:
        """Keep the current text of a note because something refers to this edition. Tell whether it was copied."""

    def release(self, address: str, refs: Iterable[Ref]) -> list[str]:
        """Delete archived editions that lost their last pin when ``refs`` were removed from an instance.

        Return their references.
        """

    def relink(self, old: str, new: str) -> dict[str, Any]:
        """Rewrite every stored reference to the address ``old`` so that it leads to ``new``."""

    def count_references(self, addresses: Iterable[str]) -> dict[str, int]:
        """Count the stored references to each address, as far as they can be read; see :meth:`not_checked`."""

    def not_checked(self, *, links_only: bool = False, reported_broken: bool = False) -> dict[str, Any]:
        """Name what may hold references and cannot be read: the field ``not_checked`` of an answer, or nothing.

        It lists address and reason of damaged maps and files of works, and of broken instances. With
        ``links_only`` only maps count. Use ``reported_broken`` if the answer already lists broken instances.
        """

    # Files and their registered texts.

    def note_path(self, instance: Instance, value: str) -> str:
        """Normalize a path given for a note and refuse files that never are notes of the instance."""

    def is_candidate(self, instance: Instance, path: str) -> bool:
        """Tell whether an unregistered file seems to be a note."""

    def file_state(self, instance: Instance, path: str) -> FileState:
        """Compare one file with the map without changing anything."""

    def file_digests(self, instance: Instance, *, failed: dict[str, KernelError] | None = None) -> dict[str, str]:
        """Return note digests by path, optionally recording failures to read individual files."""

    def diff(self, instance: Instance, path: str) -> str | None:
        """Compare a registered file with its registered text; ``None`` when they cannot be compared."""

    def copy_of(self, instance: Instance, entry: Entry) -> bytes | None:
        """Return the kept copy of the registered text, or ``None`` when there is no exact one."""

    def copy_file(self, instance: Instance, note: str) -> Path:
        """Return where the copy of a note, given by id, lies, if there is one."""

    def keep_copy(self, instance: Instance, path: str) -> None:
        """Make a copy of a registered text if there is none and its file is unchanged."""

    # The map.

    def check(self, instance: Instance) -> tuple[Check, list[Change]]:
        """Compare files with the map and follow moved files. Return the moves as changes too."""

    def note_status(self, instance: Instance, note: str) -> tuple[str, str]:
        """Check one note by id and return its path and status: a :data:`FileState` or ``moved``."""

    def register(self, instance: Instance, paths: Sequence[str], values: Mapping[str, Any], *, accept: bool = False,
                 force: bool = False, moved_from: str | None = None) -> list[Registered]:
        """Register new files and edits, all or none.

        ``values`` may set ``id``, ``type`` and ``about``. ``accept`` takes only notes that are in the
        map, ``force`` also new files that the map or git ignores. ``moved_from`` is the former path.
        """

    def register_folder_files(self, instance: Instance, named: Sequence[str], new: Sequence[str],
                              edited: Collection[str], values: Mapping[str, Any], seen: Mapping[str, str],
                              ) -> tuple[list[Registered], list[dict[str, Any]], dict[str, KernelError]]:
        """Return registered files, handovers, and failures of files found through folders."""

    def revert(self, instance: Instance, notes: Sequence[str]) -> list[tuple[str, bool]]:
        """Restore registered texts. Return each path and whether the file had to be written."""

    def describe(self, instance: Instance, target: str, values: Mapping[str, Any]) -> tuple[str, Entry | Folder]:
        """Change map fields of a note, or describe a folder."""

    def forget(self, instance: Instance, target: str, *, force: bool = False) -> Forgotten:
        """Remove a note or the description of a folder from the map. Files stay."""

    def ignore(self, instance: Instance, add: Sequence[str], remove: Collection[str]) -> tuple[list[str], list[str]]:
        """Change the ``ignore`` globs. Return them and the registered files they match, which stay registered."""

    def types_of(self, instance: Instance) -> list[dict[str, Any]]:
        """Describe the note types available in an instance."""

    def relations_of(self, instance: Instance) -> list[Relation]:
        """Return the relations available in an instance."""

    # Notes that change their instance.

    def follow(self, instance: Instance) -> list[dict[str, Any]]:
        """Hand over the notes whose files crossed the border of an instance and describe them.

        While a damaged file may refer to them they stay where they are; see :meth:`not_checked`.
        """

    def arrivals(self, instance: Instance, paths: Sequence[str], moved_from: str | None,
                 values: Mapping[str, Any] = MappingProxyType({}), *, accept: bool = False,
                 force: bool = False) -> list[dict[str, Any]]:
        """Hand over the notes that came from other instances to the paths being registered.

        The arguments are those of the :meth:`register` that follows. If it would be refused, this is
        refused with the same error and nothing is handed over.
        """

    def origin(self, instance: Instance, path: str, note: str | None, moved_from: str | None) -> Origin | None:
        """Find the note that a file being registered is, when it lay elsewhere before. Nothing is written.

        ``note`` is the id given for it and ``moved_from`` its former path, or its name in another instance.
        """

    def enclosed(self, outer: Instance, inner: Instance) -> list[NoteMove]:
        """Return the notes in the map of ``outer`` whose files belong to ``inner``, which lies in its folder."""

    def transfer(self, moves: Sequence[NoteMove], *, folders: bool = False) -> Transferred:
        """Hand notes over and correct every reference to them. ``folders`` takes folder descriptions along."""

    # Answers.

    def claims(self, address: str | None = None) -> list[dict[str, Any]]:
        """List files that several maps have, or a map although they lie in the folder of another instance."""

    def problems(self, instances: Iterable[Instance]) -> dict[str, dict[str, Any] | KernelError]:
        """List the problems of instances by address and kind, or say why one cannot be looked at."""

    def describe_registered(self, items: Sequence[Registered], *, unavailable: Collection[str] = (),
                            ) -> list[dict[str, Any]]:
        """Describe registered files, without reading prose at known unavailable project paths."""

    def describe_moves(self, changes: Sequence[Change]) -> list[dict[str, Any]]:
        """Describe the moves found by a check."""

    def publish(self) -> list[dict[str, Any]]:
        """Tell every observer about all recorded changes together, once, and return what they answered."""


class StorageFactory(Protocol):
    """Opens the notes of a project, for example the class ``Storage`` itself.

    ``observers`` learn of changes when they are published, and ``rename_observers`` at once of notes
    that got another address or id. ``map_observers`` learn of written maps under the lock.
    ``reference_sources`` name references to notes that others keep,
    and ``reference_rewriters`` correct them. In ``kept`` the storage may leave what it can use again in the next
    command of the same process.
    """

    def __call__(self, project: Project, *, observers: Sequence[Observer] = (),
                 rename_observers: Sequence[RenameObserver] = (), map_observers: Sequence[MapObserver] = (),
                 reference_sources: Sequence[ReferenceSource] = (),
                 reference_rewriters: Sequence[Rewriter] = (), kept: Kept | None = None) -> StorageService:
        """Open the storage. This must be cheap: a command may do it several times."""
