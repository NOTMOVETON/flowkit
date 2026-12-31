"""The state of a project as every other area sees it: the default of ``StateService``."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any

from ..errors import KernelError
from ..io import yaml
from ..io.files import read_text, write_text
from ..io.paths import anchored
from ..io.store import Store
from ..project.tree import Instance
from ..storage.api import Correction, HeldRef, Rewritten, StorageService
from . import closing, git, held, merge_files
from .api import BegunWork, Merged
from .changing import remove, update
from .kinds import KINDS
from .memory import Memory
from .merge import Conflict, Side
from .ops import pick
from .parts import Kind, Part
from .work_rules import OPEN, Works, begin, cancelled_prerequisites, live_work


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
        try:
            text = read_text(*anchored(self.storage.root, part.file))
        except KernelError as exc:
            if exc.code == "missing_file":
                return {}
            raise
        try:
            data = yaml.load_value(text)
            if data is None:
                return {}
            if not isinstance(data, dict):
                raise KernelError("invalid_value", "Expected a mapping.")
            return self.kinds[part.kind].load(part, data)
        except KernelError as exc:
            raise KernelError("invalid_state", f"{part.file}: {exc.message}", path=str(part.file),
                              reason=exc.as_dict()) from exc

    def read_item(self, part: Part, rest: str) -> Any:
        """Return a part, or with ``rest`` what lies at that dotted path in it; ``None`` when absent."""
        content = self.read(part)
        return pick(content, rest.split(".")) if rest else content

    def checked(self, part: Part, content: Any) -> dict[str, Any]:
        """Check complete new content, for example from an operation, and return it normalized."""
        if not isinstance(content, dict):
            raise KernelError("invalid_value", f"The state part {part.name} must be a mapping.", part=part.name)
        return self.kinds[part.kind].validate(part, content)

    def replace(self, part: Part, content: Any) -> None:
        """Check complete new content and write it."""
        self.write(part, self.checked(part, content))

    def text(self, part: Part, content: dict[str, Any]) -> str:
        """Return the text of the file of a part with this content."""
        return yaml.dump(self.kinds[part.kind].dump(part, content))

    def write(self, part: Part, content: dict[str, Any]) -> None:
        """Write content that has been checked already."""
        write_text(*anchored(self.storage.root, part.file), self.text(part, content))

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

    def closed(self, instance: Instance) -> Works:
        """Return the closed works of an instance."""
        return closing.read_archive(self.storage.root, instance.places["archive"])

    def closed_file(self, instance: Instance) -> Path:
        """Return where the closed works of an instance lie."""
        return instance.places["archive"] / closing.ARCHIVE_FILE

    def live_work(self, part: Part, name: str) -> dict[str, Any]:
        """Return a live work or say why there is none."""
        return live_work(self.read(part), self.closed(part.instance), name)

    def begun(self, part: Part, name: str, skill: str) -> BegunWork:
        """Return a live work as it is once ``skill`` was opened for it, without writing it."""
        works, archive = self.read(part), self.closed(part.instance)
        record = begin(works, archive, name, skill)
        waiting = works[name]["status"] == OPEN
        return BegunWork(record, cancelled_prerequisites(works, archive, record) if waiting else [])

    def begin(self, part: Part, name: str, skill: str) -> None:
        """Note in a work which skill was opened for it."""
        works = self.read(part)
        record = begin(works, self.closed(part.instance), name, skill)
        if record != works[name]:
            self.write(part, {**works, name: {**record, "updated": self.today}})

    def reopen(self, part: Part, name: str) -> tuple[dict[str, Any], list[str]]:
        """Move a closed work back with the status ``open``. Return it and the editions no longer kept."""
        return closing.reopen(self, part, name)

    def move(self, part: Part, name: str, other: str, *, after: bool) -> list[str]:
        """Put a work right before or after a sibling and return the new order of the siblings."""
        return closing.move(self, part, name, other, after=after)

    def held_refs(self) -> Iterator[HeldRef]:
        """List the materials of all works, live and closed; closed ones pin editions."""
        return held.held_refs(self)

    def rewrite_refs(self, change: Correction) -> Iterator[Rewritten]:
        """Correct the materials of all works, live and closed, after an address or an id changed."""
        return held.rewrite_refs(self, change)

    # Merging, also by git.

    def merged(self, part: Part, base: dict[str, Any], ours: dict[str, Any],
               theirs: dict[str, Any]) -> tuple[dict[str, Any], list[Conflict]]:
        """Merge three versions of the content of a part and return it with the conflicts."""
        return merge_files.merge_contents(part.kind, base, ours, theirs)

    def merge_texts(self, base: str, ours: str, theirs: str, path: str, prefer: Side = "ours") -> Merged:
        """Merge three versions of the map, state or archive file at ``path``."""
        return merge_files.merge_texts(base, ours, theirs, path, prefer)

    def merged_files(self) -> list[str]:
        """List the files of the project that FlowKit can merge, relative to its root."""
        return git.merged_files(self.storage.project)

    def setup_git(self) -> dict[str, Any]:
        """Name the merge driver in ``.gitattributes`` and in the local configuration. Safe to repeat."""
        return git.setup_git(self.storage.project)

    def refresh_git(self) -> dict[str, Any]:
        """Keep the list in ``.gitattributes`` right after instances changed, if the project has one."""
        return git.refresh_git(self.storage.project)

    def driver_missing(self) -> bool:
        """Tell whether ``.gitattributes`` names the merge driver but git does not know it here."""
        return git.driver_missing(self.storage.root)
