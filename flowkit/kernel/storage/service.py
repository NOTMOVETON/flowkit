"""The notes of a project as every other area sees them: the default of ``StorageService``.

:class:`Storage` holds what the modules of this area share during one command and is their only
way out. The work itself is done by functions that take the storage first.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from functools import cached_property
from pathlib import Path
from types import MappingProxyType
from typing import Any

from ..errors import KernelError
from ..io.content import read_content, unified_diff
from ..io.git import ignored_by_git
from ..io.kept import Kept
from ..io.paths import contains, join
from ..project.tree import Instance, Project
from . import (
    archive, check, crossing, definitions, describe, links, problems, register, relink, report, scan, transfer, unread,
)
from .digests import Digests
from .map import Entry, Folder, InstanceMap
from .maps import ProjectMaps
from .model import (
    Change, Check, Edge, FileState, Forgotten, HeldRef, Linked, MapObserver, Name, NoteMove, Observer, Origin, ReferenceSource,
    Registered, Relation, RenameObserver, Rewriter, Target, Transferred, Unread,
)
from .refs import Ref
from .shadow import Shadows


class Storage:
    """The notes of a project. To write, create it and use it inside the project lock.

    ``observers`` are called by :meth:`publish` after the lock is released, so that they may take
    it themselves. The change is written by then, so an observer cannot refuse it; one that raises is
    reported in the answer.
    """

    def __init__(self, project: Project, *, observers: Sequence[Observer] = (),
                 rename_observers: Sequence[RenameObserver] = (), map_observers: Sequence[MapObserver] = (),
                 reference_sources: Sequence[ReferenceSource] = (),
                 reference_rewriters: Sequence[Rewriter] = (), kept: Kept | None = None) -> None:
        self.project = project
        self.kept = kept or Kept()
        self._map_observers = tuple(map_observers)
        self.maps = ProjectMaps(project, self.kept, self._map_observers)
        self.digests = Digests(project.root)
        self.shadows = Shadows(project.root, self.digests)
        self.reference_sources = tuple(reference_sources)
        self.reference_rewriters = tuple(reference_rewriters)
        self._observers = tuple(observers)
        self._rename_observers = tuple(rename_observers)
        self._pending: list[Change] = []

    @property
    def root(self) -> Path:
        """The project root."""
        return self.project.root

    # What the modules of this area share.

    def hidden(self, instance: Instance, content: InstanceMap) -> frozenset[str]:
        """Return what git ignores in the project, but for folders that FlowKit was told to look after.

        These are the folder of the instance and the folders its map describes.
        """
        wanted = [instance.path, *(join(instance.path, folder) for folder in content.folders)]
        return frozenset(path for path in self._ignored if not any(contains(path, folder) for folder in wanted))

    @cached_property
    def _ignored(self) -> frozenset[str]:
        return ignored_by_git(self.root)

    def record(self, changes: Iterable[Change]) -> None:
        """Remember changes for the observers."""
        self._pending += changes

    def renamed(self, names: Mapping[Name, Name]) -> None:
        """Tell the observers right away that notes have other addresses or ids now."""
        for observer in self._rename_observers if names else ():
            observer(self.project, names)

    def held(self) -> list[HeldRef | Unread]:
        """Return the references kept outside maps, and the files there that cannot be read."""
        return [item for source in self.reference_sources for item in source(self.project)]

    def held_refs(self) -> list[HeldRef]:
        """Return the references kept outside maps, as far as they can be read."""
        return [item for item in self.held() if isinstance(item, HeldRef)]

    def reread(self) -> Storage:
        """Return the storage as it is on disk now, after its files were written directly."""
        return Storage(self.project, rename_observers=self._rename_observers,
                       map_observers=self._map_observers, reference_sources=self.reference_sources,
                       reference_rewriters=self.reference_rewriters, kept=self.kept)

    # References and links.

    def owner_of(self, acting: Instance, ref: Ref) -> Instance:
        """Return the instance a reference points into, if it is visible from the acting one."""
        return links.owner_of(self, acting, ref)

    def resolve(self, acting: Instance, ref: Ref) -> Target:
        """Find the note a reference names as seen from the acting instance."""
        return links.resolve(self, acting, ref)

    def edges(self) -> Iterator[Edge]:
        """Go through every link in all maps of the project."""
        return links.edges(self)

    def links_of(self, acting: Instance, ref: Ref) -> dict[str, Any]:
        """Describe the outgoing and incoming links of a note."""
        return links.links_of(self, acting, ref)

    def link(self, acting: Instance, note: str, relation: str, targets: Sequence[str]) -> Linked:
        """Add links from a note of the acting instance, all or none."""
        return links.link(self, acting, note, relation, targets)

    def unlink(self, acting: Instance, note: str, relation: str, targets: Sequence[str]) -> Linked:
        """Remove links of a note. The targets need not exist any more, but the links must."""
        return links.unlink(self, acting, note, relation, targets)

    def pin(self, target: Target) -> bool:
        """Keep the current text of a note because something refers to this edition. Tell whether it was copied."""
        return archive.pin(self, target.instance, target.path, target.entry, target.entry.edition)

    def release(self, address: str, refs: Iterable[Ref]) -> list[str]:
        """Delete archived editions that lost their last pin and return their references."""
        return archive.release(self, address, refs)

    def relink(self, old: str, new: str) -> dict[str, Any]:
        """Rewrite every stored reference to the address ``old`` so that it leads to ``new``."""
        return relink.relink(self, old, new)

    def count_references(self, addresses: Iterable[str]) -> dict[str, int]:
        """Count the stored references to each address, as far as they can be read."""
        return relink.count_references(self, addresses)

    def not_checked(self, *, links_only: bool = False, reported_broken: bool = False) -> dict[str, Any]:
        """Name unreadable references, omitting reasons already reported as broken when requested."""
        places = unread.unread_maps(self) if links_only else unread.unread(self, reported_broken=reported_broken)
        return unread.not_checked(places)

    # Files and their registered texts.

    def note_path(self, instance: Instance, value: str) -> str:
        """Normalize a path given for a note and refuse files that never are notes of the instance."""
        return scan.note_path(self.project, instance, value, self.maps.of(instance).files)

    def is_candidate(self, instance: Instance, path: str) -> bool:
        """Tell whether an unregistered file seems to be a note."""
        return check.is_candidate(self, instance, self.maps.of(instance), path)

    def file_state(self, instance: Instance, path: str) -> FileState:
        """Compare one file with the map without changing anything."""
        entry = self.maps.of(instance).files.get(path)
        if entry is None:
            return "new"
        digest = self.digests.of(join(instance.path, path))
        self.digests.save()
        return "missing" if digest is None else "unchanged" if digest == entry.digest else "changed"

    def file_digests(self, instance: Instance, *, failed: dict[str, KernelError] | None = None) -> dict[str, str]:
        """Return the digests of note files, optionally keeping failures to read individual inputs."""
        content = self.maps.of(instance)
        seen = set(scan.scan(self.project, instance, content.ignore, self.hidden(instance, content)))
        result = {}
        for path in sorted(seen | content.files.keys()):
            try:
                digest = self.digests.of(join(instance.path, path))
                if digest is not None:
                    result[path] = digest
                elif failed is not None and path in seen:
                    failed[path] = KernelError("missing_file", f"No regular file at {path} in {instance.address}.",
                                               path=path)
            except KernelError as exc:
                if failed is None or exc.code != "file_error":
                    raise
                failed[path] = exc
        return result

    def diff(self, instance: Instance, path: str) -> str | None:
        """Compare a registered file with its registered text.

        The result is empty when nothing changed and ``None`` when the texts cannot be compared:
        the file is gone, not text, or has no shadow copy.
        """
        entry = self.maps.of(instance).files[path]
        before = self.copy_of(instance, entry)
        after = read_content(self.root, join(instance.path, path))
        if before is None or after is None or after.data is None:
            return None
        return unified_diff(before, after.data, path)

    def copy_of(self, instance: Instance, entry: Entry) -> bytes | None:
        """Return the kept copy of the registered text, or ``None`` when there is no exact one."""
        return self.shadows.read(instance.address, entry)

    def copy_file(self, instance: Instance, note: str) -> Path:
        """Return where the copy of a note, given by id, lies, if there is one."""
        return self.shadows.file(instance.address, note)

    def keep_copy(self, instance: Instance, path: str) -> None:
        """Make a copy of a registered text if there is none and its file is unchanged."""
        self.shadows.refresh(instance.address, self.maps.of(instance).files[path], join(instance.path, path))

    # The map.

    def check(self, instance: Instance) -> tuple[Check, list[Change]]:
        """Compare files with the map and follow moved files. Return the moves as changes too."""
        return register.check(self, instance)

    def note_status(self, instance: Instance, note: str) -> tuple[str, str]:
        """Check one note by id and return its path and status. A missing file is looked for elsewhere."""
        return register.note_status(self, instance, note)

    def register(self, instance: Instance, paths: Sequence[str], values: Mapping[str, Any], *, accept: bool = False,
                 force: bool = False, moved_from: str | None = None) -> list[Registered]:
        """Register new files and edits, all or none."""
        return register.register(self, instance, paths, values, accept=accept, force=force, moved_from=moved_from)

    def register_folder_files(self, instance: Instance, named: Sequence[str], new: Sequence[str],
                              edited: Collection[str], values: Mapping[str, Any], seen: Mapping[str, str],
                              ) -> tuple[list[Registered], list[dict[str, Any]], dict[str, KernelError]]:
        """Register a folder selection and individually named files, reporting refused folder paths."""
        return crossing.register_folder_files(self, instance, named, new, edited, values, seen)

    def revert(self, instance: Instance, notes: Sequence[str]) -> list[tuple[str, bool]]:
        """Restore registered texts. Return each path and whether the file had to be written."""
        return register.revert(self, instance, notes)

    def describe(self, instance: Instance, target: str, values: Mapping[str, Any]) -> tuple[str, Entry | Folder]:
        """Change map fields of a note, or describe a folder."""
        return describe.describe(self, instance, target, values)

    def forget(self, instance: Instance, target: str, *, force: bool = False) -> Forgotten:
        """Remove a note or the description of a folder from the map. Files stay."""
        return describe.forget(self, instance, target, force=force)

    def ignore(self, instance: Instance, add: Sequence[str], remove: Collection[str]) -> tuple[list[str], list[str]]:
        """Change the ``ignore`` globs. Return them and the registered files they match, which stay registered."""
        return describe.ignore(self, instance, add, remove)

    def types_of(self, instance: Instance) -> list[dict[str, Any]]:
        """Describe the note types of Core, the extension and the instance itself."""
        return definitions.types_of(self.project, instance)

    def relations_of(self, instance: Instance) -> list[Relation]:
        """Return the relations of Core and the extension of the instance."""
        return definitions.relations_of(self.project, instance)

    # Notes that change their instance.

    def follow(self, instance: Instance) -> list[dict[str, Any]]:
        """Hand over the notes whose files crossed the border of an instance and describe them."""
        return crossing.follow(self, instance)

    def arrivals(self, instance: Instance, paths: Sequence[str], moved_from: str | None,
                 values: Mapping[str, Any] = MappingProxyType({}), *, accept: bool = False,
                 force: bool = False) -> list[dict[str, Any]]:
        """Hand over the notes that came from other instances to the paths being registered."""
        return crossing.arrivals(self, instance, paths, moved_from, values, accept=accept, force=force)

    def origin(self, instance: Instance, path: str, note: str | None, moved_from: str | None) -> Origin | None:
        """Find the note that a file being registered is, when it lay elsewhere before. Nothing is written."""
        return crossing.origin(self, instance, path, note, moved_from)

    def enclosed(self, outer: Instance, inner: Instance) -> list[NoteMove]:
        """Return the notes in the map of ``outer`` whose files belong to ``inner``, which lies in its folder."""
        return crossing.enclosed(self, outer, inner)

    def transfer(self, moves: Sequence[NoteMove], *, folders: bool = False) -> Transferred:
        """Hand notes over and correct every reference to them in the project."""
        return transfer.transfer(self, moves, folders=folders)

    # Answers.

    def claims(self, address: str | None = None) -> list[dict[str, Any]]:
        """List files that several maps have, or a map although they lie in the folder of another instance."""
        return crossing.claims(self, address)

    def problems(self, instances: Iterable[Instance]) -> dict[str, dict[str, Any] | KernelError]:
        """List the problems of instances by address and kind, or say why one cannot be looked at."""
        return problems.problems(self, instances)

    def describe_registered(self, items: Sequence[Registered], *, unavailable: Collection[str] = (),
                            ) -> list[dict[str, Any]]:
        """Describe registered files, leaving unavailable paths out of the prose analysis."""
        return report.registrations(self, items, unavailable=unavailable)

    def describe_moves(self, changes: Sequence[Change]) -> list[dict[str, Any]]:
        """Describe the moves found by a check."""
        return report.moves(self, changes)

    def publish(self) -> list[dict[str, Any]]:
        """Tell every observer about all recorded changes together, once, and return what they answered.

        The changes are saved, so the failure of an observer is an answer too and keeps no other one from its work.
        """
        changes, self._pending = self._pending, []
        answers: list[dict[str, Any]] = []
        for observer in self._observers if changes else ():
            try:
                for answer in observer(changes):
                    answers.append(answer)
            except (KernelError, OSError) as exc:
                answers.append({"problem": _incomplete(exc).as_dict()})
        return answers


def _incomplete(exc: KernelError | OSError) -> KernelError:
    code, reason = (exc.code, exc.message) if isinstance(exc, KernelError) else ("file_error", str(exc.strerror))
    return KernelError(code, f"The change is saved, but a step after it failed ({code}): notices about it, events or "
                       "its change rule may be missing, and repeating the command does not make up for them. "
                       "`links` shows which notes rely on the changed one.", reason=reason)
