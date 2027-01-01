"""Turn changes of notes into events for the sessions that are bound to them."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Mapping

from ..io.content import read_content, unified_diff
from ..io.paths import join
from ..project.tree import Instance
from ..storage.api import Change
from .changelog import ChangeLog, Event
from .following import Following
from .news import Materials, attend, carried_materials, tell
from .noticed import Noticed
from .rules import Rule, effective_rule, is_urgent
from .signals import signal
from .texts import change_text
from .wait import nothing

if TYPE_CHECKING:
    from ..api import Kernel

_TOLD = frozenset({"new", "changed", "accepted", "moved"})
MISSING = "missing"  # Instead of a digest: the file of a note is gone.


class Recorder:
    """Writes down what one command changed. Every command makes its own."""

    def __init__(self, kernel: Kernel) -> None:
        self._kernel = kernel
        self._materials: Materials | None = None

    def registered(self, change: Change, effect: Mapping[str, Any] | None) -> None:
        """Take a change that is in the map now, with what its rule gave."""
        if change.event not in _TOLD:
            return
        kernel, folder, note = self._kernel, change.instance.path, change.entry.id
        rule = effective_rule(kernel.core, change.instance, change.map, change.path)
        if kernel.author is not None and (change.event != "moved" or change.grown):
            self._bind(kernel.author, folder, note, rule)
        if not self._concerns_anybody(folder, note, rule):
            return
        reported = Noticed(kernel.database).take(folder, change.path)
        if reported is not None and (change.event == "new" or reported == change.entry.digest):
            return  # Told already, when the text was only saved.
        self._tell(change.instance, change.path, note, rule,
                   _report(kernel, change, effect, watched=rule is not None))

    def saved(self, instance: Instance, path: str, note: str, rule: Rule | None, digest: str,
              report: Mapping[str, Any]) -> None:
        """Take a change that nobody registered: an edit without a rule, or a file that is gone."""
        if self._concerns_anybody(instance.path, note, rule) and Noticed(self._kernel.database).first(
                instance.path, path, digest):
            self._tell(instance, path, note, rule, report)

    def _bind(self, session: str, folder: str, note: str, rule: Rule | None) -> None:
        database = self._kernel.database
        if Following(database).wrote(session, folder, note, ChangeLog(database).last()):
            attend(self._kernel, session)
            if rule is not None:
                signal(self._kernel.root, [session])

    def _concerns_anybody(self, folder: str, note: str, rule: Rule | None) -> bool:
        return rule is not None or any((folder, note) in notes for notes in self._known_materials().values())

    def _known_materials(self) -> Materials:
        if self._materials is None:
            self._materials = carried_materials(self._kernel)
        return self._materials

    def _tell(self, instance: Instance, path: str, note: str, rule: Rule | None, report: Mapping[str, Any]) -> None:
        urgent = {"urgent": True} if is_urgent(rule) else {}
        tell(self._kernel, Event(instance.path, "note", path, note, {**report, **urgent}, self._kernel.author,
                                 rule is not None), self._known_materials())


def _report(kernel: Kernel, change: Change, effect: Mapping[str, Any] | None, *, watched: bool) -> dict[str, Any]:
    """Describe a change the way ``wait`` does for one it has noticed itself."""
    address = change.instance.address
    result = {**nothing(address, change.path), "changed": True, "id": change.entry.id, "edition": change.entry.edition,
              "registered": True, "watched": watched, "effects": [effect] if effect is not None else []}
    if change.event == "new":
        result["new"] = True
    elif change.event == "moved" and not change.grown:
        result.update(diff="", previous_path=change.previous_path)
    else:
        now = read_content(kernel.root, join(change.instance.path, change.path))
        known = (change.before is not None and now is not None and now.data is not None
                 and now.digest == change.entry.digest)
        result["diff"] = unified_diff(change.before, now.data, change.path) if known else None
    if change.dependents:
        result["dependents"] = [item.seen_from(address) for item in change.dependents]
    return {**result, "text": change_text(result)}
