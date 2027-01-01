"""What the storage area tells others: changes, links, checks and notes on their way to another instance."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Literal, Mapping, Protocol, Sequence

from ..errors import KernelError
from ..project.tree import Instance, Project
from .map import Entry, InstanceMap
from .refs import Ref

Event = Literal["new", "changed", "accepted", "moved", "found", "described", "forgotten"]
FileState = Literal["new", "unchanged", "changed", "missing"]
Name = tuple[str, str]  # address and note id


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


@dataclass(frozen=True)
class Relation:
    """A relation with the types it may join. Types are written ``owner.name``; ``None`` means any."""

    name: str
    owner: str
    description: str
    sources: tuple[str, ...] | None
    targets: tuple[str, ...] | None


@dataclass(frozen=True)
class Move:
    """A registered file found under another path with the same content."""

    id: str
    old: str
    new: str


@dataclass(frozen=True)
class Check:
    """Paths of an instance by status.

    ``new`` are the files that seem to be notes, ``other`` counts the rest of the unregistered ones.
    """

    unchanged: tuple[str, ...]
    changed: tuple[str, ...]
    missing: tuple[str, ...]
    moved: tuple[Move, ...]
    new: tuple[str, ...]
    other: int = 0


@dataclass(frozen=True)
class Registered:
    """The outcome for one path. ``change`` is absent when there was nothing to do."""

    instance: Instance
    path: str
    entry: Entry
    change: Change | None


@dataclass(frozen=True)
class Forgotten:
    """What was removed from the map. ``change`` is absent for a folder. ``users`` refer to it still."""

    path: str
    change: Change | None
    editions: tuple[str, ...] = ()
    users: tuple[str, ...] = ()


@dataclass(frozen=True)
class Linked:
    """What adding or removing links did. ``editions`` were archived or deleted."""

    path: str
    entry: Entry
    refs: tuple[str, ...]
    editions: tuple[str, ...]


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
class HeldRef:
    """A reference kept outside maps, for example in the archive of closed works."""

    address: str
    ref: Ref
    holder: str


@dataclass(frozen=True)
class Unread:
    """Something of the instance at ``address`` that cannot be read, so nobody knows what it refers to.

    ``file`` is the damaged file, relative to the project. It is absent when the whole instance is broken.
    """

    address: str
    error: KernelError
    file: str | None = None

    def as_dict(self) -> dict[str, Any]:
        """Return the address and the reason, which names the file."""
        named = self.file is None or self.file in self.error.message
        return {"instance": self.address, "problem": {
            "code": self.error.code, "message": self.error.message if named else f"{self.file}: {self.error.message}"}}


@dataclass(frozen=True)
class Rewritten:
    """The new text of one file and how many references in it were corrected."""

    instance: str
    kind: str
    file: Path
    text: str
    references: int


class Correction(Protocol):
    """Knows which references have to change and how."""

    def rewrite(self, references: Sequence[str], holder: str) -> tuple[list[str], int]:
        """Correct references written in the instance at ``holder``. Return them and how many changed."""


@dataclass(frozen=True)
class Origin:
    """The registered note that a file is, although it lies elsewhere now.

    ``path`` is its former path in ``instance``, ``file`` the present one, relative to the project.
    """

    instance: Instance
    path: str
    file: str


# An observer gets the changes of one command together. The mappings it returns are shown in the result.
Observer = Callable[[Sequence[Change]], "Iterable[dict[str, Any]]"]
# Hears of notes that got another address or id: each with its name before and after. What an area
# remembers about a note moves along. The caller holds the project lock.
RenameObserver = Callable[[Project, Mapping[Name, Name]], None]
# Hears of successfully written maps, by address, while the project lock is still held.
MapObserver = Callable[[Project, Mapping[str, InstanceMap]], None]
# Names every reference that some other store keeps, and its files that cannot be read. Pinned references keep
# archived editions alive.
ReferenceSource = Callable[[Project], "Iterable[HeldRef | Unread]"]
# Lets another area correct the references it keeps in files of its own.
Rewriter = Callable[[Project, Correction], Iterable[Rewritten]]
