"""What reaches one session without a question: the files that tell of it, and the reports."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator

from ..io.files import project_lock
from ..io.paths import PROJECT_FILE
from ..project.instance import INSTANCE_FILE
from ..project.mapfile import MAP_FILE
from ..project.tree import Instance
from ..state.api import StateService, part_of, parts_of
from ..storage.api import StorageService
from .arrivals import notice_arrivals, ruled_folders
from .changelog import ChangeLog, Event
from .following import Binding, Following
from .news import concerns, materials_of
from .rules import Rule, effective_rule
from .signals import signal_file
from .works import Works

if TYPE_CHECKING:
    from ..api import Kernel


@dataclass(frozen=True)
class Bound:
    """A binding that has something to tell. ``note`` and ``path`` are set for a note, ``rule`` if it has one."""

    binding: Binding
    instance: Instance
    note: str = ""
    path: str = ""
    rule: Rule | None = None


class Feed:
    """The bindings of one session, seen in the project as it is on disk now."""

    def __init__(self, kernel: Kernel, session: str, storage: StorageService) -> None:
        self._kernel = kernel
        self._session = session
        self._storage = storage
        self._instances = {item.path: item for item in storage.project.instances.values()
                           if item.address in storage.maps.all()}
        self._bindings = Following(kernel.database).of_session(session)

    @property
    def _state(self) -> StateService:
        return self._kernel.open_state(self._storage)

    def bound(self, instance: str | None = None) -> list[Bound]:
        """Return what binds the session now, in one instance, given by its folder, or in all.

        A note that it wrote binds it only as long as the note has a change rule.
        """
        found = []
        for item in self._bindings:
            place = self._instances.get(item.instance)
            if place is None or item.until is not None or instance not in (None, item.instance):
                continue
            if item.kind != "wrote":
                if item.kind == "follow" or item.target.partition(".")[0] in parts_of(place):
                    found.append(Bound(item, place))
            elif (note := self._note(item, place, item.target)) is not None and note.rule is not None:
                found.append(note)
        return found

    def _note(self, binding: Binding, instance: Instance, note: str) -> Bound | None:
        content = self._storage.maps.of(instance)
        path = content.paths.get(note)
        return None if path is None else Bound(binding, instance, note, path, effective_rule(
            self._storage.project.core, instance, content, path))

    def notes(self) -> Iterator[Bound]:
        """Go through the notes whose edits the session hears of."""
        for item in self.bound():
            if item.note:
                yield item
            elif item.binding.kind == "work":
                for folder, note in sorted(materials_of(self._state, [item.binding])[
                        item.binding.instance, item.binding.target]):
                    if folder in self._instances and (
                            found := self._note(item.binding, self._instances[folder], note)) is not None:
                        yield found
            else:
                for note in self._storage.maps.of(item.instance).paths:
                    found = self._note(item.binding, item.instance, note)
                    if found is not None and found.rule is not None:
                        yield found

    def watched(self) -> list[dict[str, Any]]:
        """List the files, and the folders for new ones, that tell of what the session is bound to."""
        shown: dict[str, dict[str, Any]] = {}

        def add(path: Path, item: Bound, **more: Any) -> None:
            shown.setdefault(str(path), {"path": str(path), "instance": item.instance.address,
                                         "why": item.binding.kind, **more})
        for item in self.notes():
            add(item.instance.folder / item.path, item, id=item.note,
                **({"on_change": item.rule} if item.rule is not None else {}))
        for item in self.bound():
            if item.binding.kind == "follow":
                for part in self._state.works_parts(item.instance):
                    add(part.file, item)
                for folder in ruled_folders(item.instance, self._storage.maps.of(item.instance)):
                    # Watching the instance root recursively would wake for files without a rule too.
                    if folder != item.instance.folder:
                        add(folder, item, folder=True)
            elif item.binding.kind == "work":
                add(part_of(item.instance, item.binding.target.partition(".")[0]).file, item)
        return sorted(shown.values(), key=lambda node: node["path"])

    def declared_in(self) -> list[str]:
        """List the files whose change can change the result of :meth:`watched`."""
        files, root = {signal_file(self._storage.root, self._session)}, self._storage.root
        for item in self.bound():
            if item.binding.kind == "follow":
                files |= {root / PROJECT_FILE, item.instance.folder / INSTANCE_FILE, item.instance.folder / MAP_FILE}
            elif item.binding.kind == "work":
                files.add(part_of(item.instance, item.binding.target.partition(".")[0]).file)
        return sorted(map(str, files))

    def notice(self) -> None:
        """Compare the works and the folders of the instances the session is bound to with what was reported."""
        with project_lock(self._storage.root):
            state = self._state
            places = {item.binding.instance: item for item in self.bound() if item.binding.kind != "wrote"}
            for item in places.values():
                Works(self._kernel).notice(state, item.instance)
        for item in self.bound():
            if item.binding.kind == "follow":
                notice_arrivals(self._kernel, self._storage, item.instance)

    def news(self, instance: str | None = None) -> dict[int, Event]:
        """Return what the session has to hear, in one instance, given by its folder, or in all, oldest first."""
        # Another process, or a comparison just now, may have ended the carrying of a work.
        self._bindings = Following(self._kernel.database).of_session(self._session)
        if not self._bindings:
            return {}
        materials = materials_of(self._state, self._bindings)
        # A binding to one instance may also tell of materials that lie in another one.
        chosen = [item for item in self._bindings if instance in (None, item.instance)]
        log = ChangeLog(self._kernel.database)
        events = log.news(self._session, min(item.since for item in self._bindings))
        matched = {seq: event for seq, event in events.items()
                   if any(item.covers(seq) and concerns(item, event, materials) for item in chosen)}
        # One event can match both a current binding and a work that ended; a takeover carries the more specific text.
        return dict(sorted((matched | log.kept(self._session, instance)).items()))
