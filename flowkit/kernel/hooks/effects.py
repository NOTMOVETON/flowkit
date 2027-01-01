"""Carry out the rule of a note that changed."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Iterator, Mapping, Sequence

from ..errors import KernelError
from ..io.content import read_content, unified_diff
from ..io.files import project_lock, task_lock
from ..io.paths import join
from ..operations.call import Outcome, current_instance, given_parts, run_in_instance, save_parts
from ..project.tree import Instance
from ..state.api import StateService
from ..storage.api import Change, StorageService
from .log import HookLog
from .recorder import Recorder
from .rules import effective_rule

if TYPE_CHECKING:
    from ..api import Kernel

_FIRING = frozenset({"new", "changed", "accepted", "found"})
# Failures that go away without a change of the note, so the operation is tried again.
_TRY_AGAIN = frozenset({"code_not_approved", "unknown_operation", "state_changed", "secret_missing",
                        "secret_not_granted", "invalid_secret"})


class HookObserver:
    """Answers every change of a note that has a rule with what the rule asks for.

    An answer, an effect, has ``instance``, ``path``, ``id``, ``event``, ``edition`` and ``action``.
    ``notify`` adds ``diff``, ``hint`` adds ``hint``, ``operation`` adds the name as ``operation`` and
    either ``result`` or ``problem``. Nothing is raised, because the change is already made. Then the
    change is written down for the sessions that are bound to the note.
    """

    def __init__(self, kernel: Kernel) -> None:
        self._kernel = kernel
        # What failed after an operation had changed something: the observers of these changes report it.
        self._incomplete: list[dict[str, Any]] = []

    def __call__(self, changes: Sequence[Change]) -> Iterator[dict[str, Any]]:
        """Observe the changes of one command."""
        recorder = Recorder(self._kernel)
        for change in changes:
            effect = self._observe(change)
            if effect is not None:
                yield effect
            yield from self._incomplete
            self._incomplete = []
            recorder.registered(change, effect)

    def _observe(self, change: Change) -> dict[str, Any] | None:
        if change.event not in _FIRING and not (change.event == "moved" and change.grown):
            return None
        rule = effective_rule(self._kernel.core, change.instance, change.map, change.path)
        if rule is None:
            return None
        effect: dict[str, Any] = {
            "instance": change.instance.address, "path": change.path, "id": change.entry.id, "event": change.event,
            "edition": change.entry.edition, "action": rule if isinstance(rule, str) else next(iter(rule))}
        try:
            outcome = self._carry_out(change, rule)
        except KernelError as exc:
            outcome = {"problem": exc.as_dict()}
        except OSError as exc:
            outcome = {"problem": KernelError("file_error", f"A file could not be accessed: {exc.strerror}.",
                                              path=str(exc.filename or "")).as_dict()}
        return None if outcome is None else {**effect, **outcome}

    def _carry_out(self, change: Change, rule: str | Mapping[str, str]) -> dict[str, Any] | None:
        """Return what to add to the effect, or ``None`` when the hooks are done with this text."""
        log, folder = HookLog(self._kernel.database), change.instance.path
        content = read_content(self._kernel.root, join(folder, change.path))
        found = change.event == "found"
        digest = content.digest if found and content is not None else change.entry.digest
        try:
            if isinstance(rule, Mapping) and "operation" in rule:
                return self._operation(change, rule["operation"], digest, log)
            if log.outcome(folder, change.path, digest) == "made":
                return None
            if isinstance(rule, Mapping):
                return {"hint": rule["hint"]}
            known = change.before is not None and content is not None and content.data is not None
            return {"diff": unified_diff(change.before, content.data, change.path) if known else None}
        finally:
            if not found:
                log.forget(folder, change.path)

    def _operation(self, change: Change, name: str, digest: str, log: HookLog) -> dict[str, Any] | None:
        """Run the operation of a rule once for each text, without keeping others from their work."""
        kernel, found, folder = self._kernel, change.event == "found", change.instance.path
        # A check does not wait for an operation that another session has started for the same edit.
        with task_lock(kernel.root, "hook", folder, change.path, wait=not found) as ours:
            if not ours:
                return None
            with project_lock(kernel.root):
                known = log.outcome(folder, change.path, digest)
                if known in ("made", "ran") or (known == "failed" and found):
                    return None
                state, instance = self._state(change.instance)
                before, given = state.storage.file_digests(instance), given_parts(state, instance)
            answer: dict[str, Any] = {"operation": name}
            inputs = {"path": change.path, "id": change.entry.id, "event": change.event,
                      "edition": change.entry.edition}
            outcome = Outcome({}, {}, {})
            try:
                outcome = run_in_instance(kernel, state, instance, name, inputs, given)
                answer["result"] = outcome.result
            except KernelError as exc:
                answer["problem"] = exc.as_dict()
            with project_lock(kernel.root):
                state, instance = self._state(change.instance)
                try:
                    with (kernel.changing_state(state, instance),
                          save_parts(state, instance, given, outcome.contents) as saved):
                        if saved:
                            answer["saved"] = sorted(saved)
                except KernelError as exc:
                    answer = {"operation": name, "problem": exc.as_dict()}
                if found and answer.get("problem", {}).get("code") not in _TRY_AGAIN:
                    log.record(folder, change.path, digest, "failed" if "problem" in answer else "ran")
                answer.update(_adopt(state.storage, instance, before, outcome.files, log))
        self._incomplete = [item for item in state.storage.publish() if "problem" in item]
        return answer

    def _state(self, known: Instance) -> tuple[StateService, Instance]:
        """Read the project again. What an operation changes reaches the index and the notices, but no hook."""
        storage = self._kernel.open_storage(without=self)
        return self._kernel.open_state(storage), current_instance(storage.project, known)


def repeats(effect: Mapping[str, Any]) -> bool:
    """Tell whether every check gives an effect again until the edit is registered."""
    return effect["action"] != "operation" or effect.get("problem", {}).get("code") in _TRY_AGAIN


def _adopt(storage: StorageService, instance: Instance, before: Mapping[str, str], written: Mapping[str, str],
           log: HookLog) -> dict[str, list[str]]:
    """Register the notes that an operation says it has edited, and remember its other files.

    A new file needs a type and a description from the agent, and a note that had an unregistered
    edit before is still up to the owner. Both stay unregistered, but no hook fires for these texts.
    ``written`` holds the files the operation named with their digests right after it ended. Any
    other file that changed meanwhile may be the work of somebody else, so it is only reported.
    """
    files = storage.maps.of(instance).files
    edited = {path: digest for path, digest in storage.file_digests(instance).items()
              if digest != before.get(path) and not (path in files and files[path].digest == digest)}
    own = [path for path, digest in edited.items() if written.get(path) == digest]
    clean = [path for path in own if path in files and files[path].digest == before.get(path)]
    if clean:
        storage.register(instance, clean, {})
    left, others = [path for path in own if path not in clean], [path for path in edited if path not in own]
    for path in left:
        log.record(instance.path, path, edited[path], "made")
    return {key: paths for key, paths in (("registered", clean), ("unregistered", left), ("changed_meanwhile", others))
            if paths}
