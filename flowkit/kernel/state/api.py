"""The public side of the state area: its data and the service that other areas call.

Other areas import only this module and get a :class:`StateService` from ``kernel.open_state``.
Another implementation takes the place of the default one as ``kernel.services.state``; a new kind
of part is one more :class:`Kind` in ``kernel.state_kinds``.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ContextManager, Protocol

from ..io.store import Store
from ..project.tree import Instance
from ..storage.api import Correction, HeldRef, Rewritten, StorageService, Unread
from .memory import move_memory
from .merge import Conflict, MergeForm, Side
from .ops import FieldPath, Op
from .parts import Kind, Listed, Part, Update, find_part, part_of, parts_of
from .work_rules import ACTIVE, Works

__all__ = ["ACTIVE", "BegunWork", "Conflict", "FieldPath", "Kind", "Listed", "MergeForm", "Merged", "Op", "Part",
           "ReopenedWork", "SessionMemory", "StateFactory", "StateService", "Update", "Works", "find_part",
           "move_memory", "part_of", "parts_of"]


@dataclass(frozen=True)
class Merged:
    """The text of the merged file and the fields that both sides had changed."""

    text: str
    conflicts: list[Conflict]


@dataclass(frozen=True)
class BegunWork:
    """A work as it is once a skill was opened for it.

    ``cancelled`` names the works it had to wait for whose result will never come, each with its
    outcome; it is empty when the work had begun before.
    """

    record: dict[str, Any]
    cancelled: list[dict[str, str]]


@dataclass(frozen=True)
class ReopenedWork:
    """A work that was brought back, the editions that are no longer kept for it, and the values that it lost
    because its extension does not declare their fields any more."""

    record: dict[str, Any]
    released: list[str]
    dropped: dict[str, Any]


class SessionMemory(Protocol):
    """What one session has seen of the state, and which works sessions have open.

    Without a session nothing is remembered.
    """

    def show(self, part: Part, values: Mapping[FieldPath, Any]) -> None:
        """Remember that the session was shown, or has written, these parts of the content."""

    def show_changes(self, part: Part, before: dict[str, Any], after: dict[str, Any]) -> None:
        """Remember that the session knows the fields in which two contents differ, and nothing else."""

    def enter(self, part: Part, work: str) -> None:
        """Remember that the session is busy with a work."""

    def leave(self, part: Part, work: str) -> None:
        """Forget who was busy with a work that was closed."""

    def elsewhere(self) -> set[tuple[str, str, str]]:
        """Return the works other sessions touched recently, as instance folder, part and name."""


class StateService(Protocol):
    """The state parts of a project during one command.

    Whoever writes creates the service and uses it inside the project lock.
    """

    @property
    def storage(self) -> StorageService:
        """The notes that the state refers to."""

    @property
    def kinds(self) -> Mapping[str, Kind]:
        """What understands the parts, by the name of their kind."""

    @property
    def today(self) -> str:
        """The date that changed works get."""

    # Parts.

    def read(self, part: Part) -> dict[str, Any]:
        """Return the content of a part as it is on disk now; an absent part is empty."""

    def read_item(self, part: Part, rest: str) -> Any:
        """Return a part, or with ``rest`` what lies at that dotted path in it; ``None`` when absent."""

    def checked(self, part: Part, content: Any, before: Mapping[str, Any] | None = None, *,
                check_names: bool = True) -> dict[str, Any]:
        """Check complete new content, for example from an operation, and return it normalized.

        With ``before``, check new names and relations of works as for ``set``. With ``check_names=False``,
        only check for new dependency cycles, as in a migration.
        """

    def text(self, part: Part, content: dict[str, Any]) -> str:
        """Return the text of the file of a part with this content."""

    def write(self, part: Part, content: dict[str, Any]) -> None:
        """Write content that has been checked already."""

    def write_parts(self, contents: Sequence[tuple[Part, dict[str, Any]]]) -> ContextManager[None]:
        """Write checked parts on entry. Restore the files if writing or the block fails."""

    def update(self, session: str, part: Part, record: str | None, operations: Sequence[str]) -> dict[str, Any]:
        """Apply the operations of one ``set`` to a record or a document, all or none.

        A value that the session has not seen is never overwritten without telling it first.
        """

    def remove(self, session: str, part: Part, record: str | None) -> dict[str, Any]:
        """Remove a whole record. One that is not as the session last saw it is shown first and stays."""

    def memory(self, session: str | None) -> SessionMemory:
        """Return what a session remembers of the state."""

    # Works.

    def works_parts(self, instance: Instance, *, disabled: bool = False) -> list[Part]:
        """Return the parts of an instance that hold works, normally without those it switched off."""

    def works_part(self, instance: Instance, work: str) -> Part:
        """Return the part in which a work lives; for an unknown name the first one that holds works."""

    def closed(self, part: Part) -> Works:
        """Return the closed works of a part."""

    def closed_file(self, part: Part) -> Path:
        """Return where the closed works of a part lie."""

    def live_work(self, part: Part, name: str) -> dict[str, Any]:
        """Return a live work or say why there is none."""

    def begun(self, part: Part, name: str, skill: str) -> BegunWork:
        """Return a live work as it is once ``skill`` was opened for it, without writing it."""

    def begin(self, part: Part, name: str, skill: str) -> None:
        """Note in a work which skill was opened for it."""

    def reopen(self, part: Part, name: str) -> ReopenedWork:
        """Move a closed work back."""

    def move(self, part: Part, name: str, other: str, *, after: bool) -> list[str]:
        """Put a work right before or after a sibling and return the new order of the siblings."""

    def held_refs(self) -> Iterator[HeldRef | Unread]:
        """List the notes that state refers to, and its files that cannot be read. Closed works pin editions."""

    def rewrite_refs(self, change: Correction) -> Iterator[Rewritten]:
        """Correct the references in state, also of closed works, after an address or an id changed."""

    def damaged(self, instance: Instance) -> list[dict[str, str]]:
        """List the state and archive files of an instance that cannot be read, each with the reason.

        An entry has ``part``, ``code`` and ``message``; the message names the file.
        """

    def disorder(self, instance: Instance) -> dict[str, list[dict[str, Any]]]:
        """List by kind what is wrong with the state of an instance: ``damaged_state`` as above, ``unknown_works``
        that a living work names, and ``work_circles`` in which works wait for each other."""

    # Merging, also by git.

    def merged(self, part: Part, base: dict[str, Any], ours: dict[str, Any],
               theirs: dict[str, Any]) -> tuple[dict[str, Any], list[Conflict]]:
        """Merge three versions of the content of a part and return it with the conflicts."""

    def merge_texts(self, base: str, ours: str, theirs: str, file: Path, prefer: Side = "ours") -> Merged:
        """Merge three versions of the map, state or archive file at an absolute path."""

    def merged_files(self) -> list[str]:
        """List the files of the project that FlowKit can merge, relative to its root."""

    def setup_git_needed(self) -> bool | None:
        """Tell whether Git setup is needed, or return ``None`` outside a working tree."""

    def setup_git(self) -> dict[str, Any]:
        """Let git merge these files with FlowKit and ignore the machine-local folder. Safe to repeat."""

    def refresh_git(self) -> dict[str, Any]:
        """Keep what git knows of these files right after instances or their extension changed.

        Nothing happens in a project where :meth:`setup_git` has never run. The answer is what a command adds to
        its own: ``gitattributes_updated`` when something changed, ``git_problem`` when it failed.
        """

    def driver_missing(self) -> bool:
        """Tell whether the project asks git for the merge driver but git does not know it here."""


class StateFactory(Protocol):
    """Opens the state of a project, for example the class ``State`` itself.

    ``kinds`` understand the parts by the name of their kind, and ``store`` is the machine-local
    database, where sessions are remembered.
    """

    def __call__(self, storage: StorageService, *, kinds: Mapping[str, Kind], store: Store) -> StateService:
        """Open the state. This must be cheap: a command may do it several times."""
