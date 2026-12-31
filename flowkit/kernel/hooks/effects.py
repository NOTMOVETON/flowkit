"""Carry out the rule of a note that changed."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Mapping

from ..errors import KernelError
from ..io.files import project_lock
from ..io.paths import join
from ..operations.call import run_in_instance, save_parts
from ..project.tree import Instance
from ..state.service import State
from ..storage.content import read_content, unified_diff
from ..storage.register import register
from ..storage.scan import scan
from ..storage.service import Change, Storage
from .log import HookLog
from .rules import effective_rule

if TYPE_CHECKING:
    from ..api import Kernel

_FIRING = frozenset({"new", "changed", "accepted", "found"})
# Failures that a person removes without touching the note, so the operation is tried again.
_BEFORE_START = frozenset({"code_not_approved", "unknown_operation"})


class HookObserver:
    """Answers every change of a note that has a rule with what the rule asks for.

    The answer, an effect, has ``instance``, ``path``, ``id``, ``event``, ``edition`` and ``action``.
    ``notify`` adds ``diff``, ``hint`` adds ``hint``, ``operation`` adds the name as ``operation`` and
    either ``result`` or ``problem``. Nothing is raised, because the change is already made.
    """

    def __init__(self, kernel: Kernel) -> None:
        self._kernel = kernel

    def __call__(self, change: Change) -> dict[str, Any] | None:
        """Observe one change."""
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
        """Run the operation of a rule once for each text."""
        kernel, found = self._kernel, change.event == "found"
        # What the operation changes reaches the index and the notices, but no hook.
        others = [observer for observer in kernel.change_observers if observer is not self]
        with project_lock(kernel.root):
            known = log.outcome(change.instance.path, change.path, digest)
            if known in ("made", "ran") or (known == "failed" and found):
                return None
            storage = Storage(kernel.project(), observers=others, reference_sources=kernel.reference_sources)
            instance = storage.project.instance(change.instance.address)
            before = _digests(storage, instance)
            answer: dict[str, Any] = {"operation": name}
            inputs = {"path": change.path, "id": change.entry.id, "event": change.event,
                      "edition": change.entry.edition}
            try:
                state = State(storage)
                answer["result"], contents = run_in_instance(kernel, state, instance, name, inputs)
                save_parts(state, instance, contents)
                if contents:
                    answer["saved"] = sorted(contents)
            except KernelError as exc:
                answer["problem"] = exc.as_dict()
            if found and answer.get("problem", {}).get("code") not in _BEFORE_START:
                log.record(instance.path, change.path, digest, "failed" if "problem" in answer else "ran")
            answer.update(_adopt(storage, instance, before, log))
        storage.publish()
        return answer


def repeats(effect: Mapping[str, Any]) -> bool:
    """Tell whether every check gives an effect again until the edit is registered."""
    return effect["action"] != "operation" or effect.get("problem", {}).get("code") in _BEFORE_START


def _digests(storage: Storage, instance: Instance) -> dict[str, str]:
    """Return the digest of every file that is or could be a note."""
    content = storage.maps.of(instance)
    paths = {*content.files, *scan(storage.project, instance, content.ignore)}
    return {path: digest for path in sorted(paths)
            if (digest := storage.digests.of(join(instance.path, path))) is not None}


def _adopt(storage: Storage, instance: Instance, before: Mapping[str, str], log: HookLog) -> dict[str, list[str]]:
    """Register the notes that an operation has edited and remember its other files.

    A new file needs a type and a description from the agent, and a note that had an unregistered
    edit before is still up to the owner. Both stay unregistered, but no hook fires for these texts.
    """
    files = storage.maps.of(instance).files
    edited = {path: digest for path, digest in _digests(storage, instance).items()
              if digest != before.get(path) and not (path in files and files[path].digest == digest)}
    clean = [path for path in edited if path in files and files[path].digest == before.get(path)]
    if clean:
        register(storage, instance, clean, {})
    left = [path for path in edited if path not in clean]
    for path in left:
        log.record(instance.path, path, edited[path], "made")
    return {**({"registered": clean} if clean else {}), **({"unregistered": left} if left else {})}
