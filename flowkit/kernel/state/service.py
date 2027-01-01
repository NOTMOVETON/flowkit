"""The state of a project as every other area sees it: the default of ``StateService``."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from datetime import date
from functools import partial
import os
from pathlib import Path
from typing import Any, ContextManager

from ..errors import KernelError
from ..io import yaml
from ..io.content import replacing_texts
from ..io.files import write_text
from ..io.paths import anchored
from ..io.store import Store
from ..project.tree import Instance
from ..storage.api import Correction, HeldRef, Rewritten, StorageService, Unread
from . import closing, git, held, merge_files
from .api import BegunWork, Merged, ReopenedWork
from .changing import remove, update
from .disorder import damaged_files, disorder
from .files import read_state_file
from .kinds import KINDS
from .memory import Memory
from .merge import Conflict, Side
from .ops import pick
from .parts import Kind, Part, part_of, parts_of
from .work_rules import OPEN, Works, begin, cancelled_prerequisites, check_new_cycles, live_work
from .works import check_replaced


class State:
    """The state parts of a project. To write, create it and use it inside the project lock."""

    def __init__(self, storage: StorageService, *, kinds: Mapping[str, Kind] = KINDS,
                 store: Store | None = None) -> None:
        self.storage = storage
        self.kinds = kinds
        self.today = date.today().isoformat()
        self._store = store or Store(storage.root)

    # Parts.

    def read(self, part: Part) -> dict[str, Any]:
        """Return the content of a part as it is on disk now; an absent part is empty."""
        return read_state_file(self.storage.root, part.file, partial(self.kinds[part.kind].load, part))

    def read_item(self, part: Part, rest: str) -> Any:
        """Return a part, or with ``rest`` what lies at that dotted path in it; ``None`` when absent."""
        content = self.read(part)
        return pick(content, rest.split(".")) if rest else content

    def checked(self, part: Part, content: Any, before: Mapping[str, Any] | None = None, *,
                check_names: bool = True) -> dict[str, Any]:
        """Check complete new content, for example from an operation, and return it normalized."""
        if not isinstance(content, dict):
            raise KernelError("invalid_value", f"The state part {part.name} must be a mapping.", part=part.name)
        kind = self.kinds[part.kind]
        result = kind.validate(part, content)
        if before is not None and kind.closes:
            if check_names:
                check_replaced(self, part, result, before)
            else:
                check_new_cycles(result, before)
        return result

    def text(self, part: Part, content: dict[str, Any]) -> str:
        """Return the text of the file of a part with this content."""
        return yaml.dump(self.kinds[part.kind].dump(part, content))

    def write(self, part: Part, content: dict[str, Any]) -> None:
        """Write content that has been checked already."""
        write_text(*anchored(self.storage.root, part.file), self.text(part, content))

    def write_parts(self, contents: Sequence[tuple[Part, dict[str, Any]]]) -> ContextManager[None]:
        """Write checked parts on entry. Restore the files if writing or the block fails."""
        return replacing_texts(self.storage.root, {part.file: self.text(part, content) for part, content in contents})

    def update(self, session: str, part: Part, record: str | None, operations: Sequence[str]) -> dict[str, Any]:
        """Apply the operations of one ``set`` to a record or a document, all or none."""
        return update(self, self.kinds[part.kind], self.memory(session), part, record, operations)

    def remove(self, session: str, part: Part, record: str | None) -> dict[str, Any]:
        """Remove a whole record. One that is not as the session last saw it is shown first and stays."""
        return remove(self, self.kinds[part.kind], self.memory(session), part, record)

    def memory(self, session: str | None) -> Memory:
        """Return what a session remembers of the state."""
        return Memory(self._store, session)

    # Works.

    def works_parts(self, instance: Instance, *, disabled: bool = False) -> list[Part]:
        """Return the parts of an instance that hold works, normally without those it switched off."""
        return [part for part in parts_of(instance, disabled=disabled).values() if self.kinds[part.kind].closes]

    def works_part(self, instance: Instance, work: str) -> Part:
        """Return the part in which a work lives; for an unknown name the first one that holds works."""
        declared = self.works_parts(instance, disabled=True)
        if not declared:
            raise KernelError("unknown_part", f"{instance.extension.id} keeps no works.", address=instance.address)
        enabled = self.works_parts(instance)
        if len(enabled) > 1:
            return next((part for part in enabled if work in self.read(part)), enabled[0])
        return part_of(instance, (enabled or declared)[0].name)

    def closed(self, part: Part) -> Works:
        """Return the closed works of a part."""
        return closing.read_archive(self.storage.root, self.closed_file(part))

    def closed_file(self, part: Part) -> Path:
        """Return where the closed works of a part lie."""
        return part.instance.places["archive"] / part.declaration["file"]

    def live_work(self, part: Part, name: str) -> dict[str, Any]:
        """Return a live work or say why there is none."""
        return live_work(self.read(part), self.closed(part), name)

    def begun(self, part: Part, name: str, skill: str) -> BegunWork:
        """Return a live work as it is once ``skill`` was opened for it, without writing it."""
        works, archive = self.read(part), self.closed(part)
        record = begin(works, archive, name, skill)
        waiting = works[name]["status"] == OPEN
        return BegunWork(record, cancelled_prerequisites(works, archive, record) if waiting else [])

    def begin(self, part: Part, name: str, skill: str) -> None:
        """Note in a work which skill was opened for it."""
        works = self.read(part)
        record = begin(works, self.closed(part), name, skill)
        if record != works[name]:
            self.write(part, {**works, name: {**record, "updated": self.today}})

    def reopen(self, part: Part, name: str) -> ReopenedWork:
        """Move a closed work back with the status ``open``."""
        return closing.reopen(self, part, name)

    def move(self, part: Part, name: str, other: str, *, after: bool) -> list[str]:
        """Put a work right before or after a sibling and return the new order of the siblings."""
        return closing.move(self, part, name, other, after=after)

    def held_refs(self) -> Iterator[HeldRef | Unread]:
        """List the notes that state refers to, and its files that cannot be read. Closed works pin editions."""
        return held.held_refs(self)

    def rewrite_refs(self, change: Correction) -> Iterator[Rewritten]:
        """Correct the references in state, also of closed works, after an address or an id changed."""
        return held.rewrite_refs(self, change)

    def damaged(self, instance: Instance) -> list[dict[str, str]]:
        """List the state and archive files of an instance that cannot be read, each with the reason."""
        return damaged_files(self, instance)

    def disorder(self, instance: Instance) -> dict[str, list[dict[str, Any]]]:
        """List by kind what is wrong with the state of an instance; kinds without findings are empty."""
        return disorder(self, instance)

    # Merging, also by git.

    def merged(self, part: Part, base: dict[str, Any], ours: dict[str, Any],
               theirs: dict[str, Any]) -> tuple[dict[str, Any], list[Conflict]]:
        """Merge three versions of the content of a part and return it with the conflicts."""
        return merge_files.merge_contents(self.kinds[part.kind].merging, base, ours, theirs)

    def merge_texts(self, base: str, ours: str, theirs: str, file: Path, prefer: Side = "ours") -> Merged:
        """Merge three versions of the map, state or archive file at an absolute path."""
        declared = next((self.kinds[part.kind].merging for instance in self.storage.project.instances.values()
                         for part in parts_of(instance, disabled=True).values() if file in self.files_of(part)), None)
        return merge_files.merge_texts(base, ours, theirs, os.path.relpath(file, self.storage.root), prefer,
                                       declared=declared, known=[kind.merging for kind in self.kinds.values()])

    def files_of(self, part: Part) -> list[Path]:
        """List where a part lies: its file and, for works, that of the closed ones."""
        return [part.file, *([self.closed_file(part)] if self.kinds[part.kind].closes else [])]

    def merged_files(self) -> list[str]:
        """List the files of the project that FlowKit can merge, relative to its root."""
        return git.merged_files(self)

    def setup_git_needed(self) -> bool | None:
        """Tell whether Git setup is needed, or return ``None`` outside a working tree."""
        return git.setup_git_needed(self)

    def setup_git(self) -> dict[str, Any]:
        """Let git merge these files with FlowKit and ignore the machine-local folder. Safe to repeat."""
        return git.setup_git(self)

    def refresh_git(self) -> dict[str, Any]:
        """Keep the list in ``.gitattributes`` right after instances changed, if the project has one."""
        return git.refresh_git(self)

    def driver_missing(self) -> bool:
        """Tell whether ``.gitattributes`` names the merge driver but git does not know it here."""
        return git.driver_missing(self.storage.root)
