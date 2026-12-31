"""What the storage functions share during one command."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any, Callable, Iterable, Literal, Sequence

from ..io.git import ignored_by_git
from ..io.paths import contains, join
from ..project.tree import Instance, Project
from .content import read_content, unified_diff
from .digests import Digests
from .map import Entry, InstanceMap
from .maps import ProjectMaps
from .refs import Ref
from .shadow import Shadows

Event = Literal["new", "changed", "accepted", "moved", "found", "described", "forgotten"]


@dataclass(frozen=True)
class Dependent:
    """A note that links to another one. ``folder`` is its instance, ``edition`` is set when the link is pinned."""

    address: str
    folder: str
    path: str
    id: str
    relation: str
    edition: int | None

    def seen_from(self, address: str) -> dict[str, Any]:
        """Describe the dependent for a reader working in the instance at ``address``."""
        note = str(Ref(self.id, self.address).seen_from(address))
        return {"note": note, "relation": self.relation, **({"pinned": self.edition} if self.edition else {})}


@dataclass(frozen=True)
class Change:
    """One change of a note.

    ``new``, ``changed``, ``accepted``, ``moved``, ``described`` and ``forgotten`` are already in
    the map. ``found`` tells that a check saw an edit that is not registered; it repeats with every
    check until someone registers or reverts the edit. ``entry`` is the map entry after the change,
    for ``forgotten`` the last one. A moved note may also have a new edition. ``map`` is the whole
    map of the instance after the change. ``before`` is the registered text that an edit replaces,
    absent when there is no copy of it.
    """

    event: Event
    instance: Instance
    path: str
    entry: Entry
    previous: Entry | None = None
    previous_path: str | None = None
    dependents: tuple[Dependent, ...] = ()
    map: InstanceMap = field(default_factory=InstanceMap, repr=False)
    before: bytes | None = field(default=None, repr=False)

    @property
    def grown(self) -> bool:
        """Tell whether a known note got a new edition."""
        return self.previous is not None and self.entry.edition > self.previous.edition


@dataclass(frozen=True)
class HeldRef:
    """A reference kept outside maps, for example in the archive of closed works."""

    address: str
    ref: Ref
    holder: str


# An observer may return a mapping to show in the result of the command that made the change.
Observer = Callable[[Change], "dict[str, Any] | None"]
# Names every reference that some other store keeps; pinned ones keep archived editions alive.
ReferenceSource = Callable[[Project], Iterable[HeldRef]]


class Storage:
    """The notes of a project. To write, create it and use it inside the project lock.

    ``observers`` are called by :meth:`publish` after the lock is released, so that they may take
    it themselves. The change is written by then, so an observer reports its own failures in its
    answer instead of raising.
    """

    def __init__(self, project: Project, *, observers: Sequence[Observer] = (),
                 reference_sources: Sequence[ReferenceSource] = ()) -> None:
        self.project = project
        self.maps = ProjectMaps(project)
        self.digests = Digests(project.root)
        self.shadows = Shadows(project.root, self.digests)
        self.reference_sources = tuple(reference_sources)
        self._observers = tuple(observers)
        self._pending: list[Change] = []

    @property
    def root(self) -> Path:
        """The project root."""
        return self.project.root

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

    def publish(self) -> list[dict[str, Any]]:
        """Tell every observer about the recorded changes once and return what they answered."""
        changes, self._pending = self._pending, []
        answers = [observer(change) for change in changes for observer in self._observers]
        return [answer for answer in answers if answer is not None]

    def held_refs(self) -> list[HeldRef]:
        """Return the references kept outside maps."""
        return [held for source in self.reference_sources for held in source(self.project)]

    def diff(self, instance: Instance, path: str) -> str | None:
        """Compare a registered file with its registered text.

        The result is empty when nothing changed and ``None`` when the texts cannot be compared:
        the file is gone, not text, or has no shadow copy.
        """
        entry = self.maps.of(instance).files[path]
        before = self.shadows.read(instance.address, entry)
        after = read_content(self.root, join(instance.path, path))
        if before is None or after is None or after.data is None:
            return None
        return unified_diff(before, after.data, path)
