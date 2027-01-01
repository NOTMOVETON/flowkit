"""Commands about changes: waiting for one, and notices for notes that rely on others."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any, Callable, Collection, Iterator, Sequence

from ..context.providers import Opened, Scope, Section
from ..errors import KernelError
from ..hooks.changelog import ChangeLog
from ..hooks.effects import HookObserver
from ..hooks.following import Following
from ..hooks.log import HookLog
from ..hooks.news import attend
from ..hooks.noticed import Noticed
from ..hooks.texts import change_text, failure_texts, failures
from ..hooks.wait import Observed, Watched, nothing, observe, wait_for_change, watch
from ..hooks.works import KnownWorks, Works
from ..io.store import session_key
from ..sessions.homes import update_homes
from ..sessions.notices import Notices
from ..storage.api import Change, StorageService
from .base import Command, arguments, flag, text
from .following import reporting, tokened, wait_for_news
from .limits import cut, paging
from .storage import ATTENTION_ORDER, changing, open_storage

if TYPE_CHECKING:
    from ..api import Kernel

NOTICES_ORDER = ATTENTION_ORDER + 10
_DEFAULT_SECONDS = 600
_MAX_SECONDS = 3600
_MAX_SHOWN = 10


def setup(kernel: Kernel) -> None:
    """Join the kernel: every registered change makes notices, fires hooks and is told to the sessions bound to
    it, as changes of works are; entries show the notices, and a session may wait for changes since it opened
    something."""
    def notify_dependents(changes: Sequence[Change]) -> tuple[()]:
        Notices(kernel.database).add(changes)
        return ()

    def move_folder(old: str, new: str) -> None:
        for area in (Notices, Following, ChangeLog, HookLog, Noticed, KnownWorks):
            area(kernel.database).move_folder(old, new)

    def note_homes(changes: Sequence[Change]) -> tuple[()]:
        update_homes(kernel, changes)
        return ()

    kernel.change_observers += [note_homes, notify_dependents, HookObserver(kernel)]
    kernel.rename_observers += [lambda project, names: Notices(kernel.database).rename(project, names),
                                lambda project, names: Following(kernel.database).rename(project, names)]
    kernel.folder_observers.append(move_folder)
    kernel.state_guards.append(lambda state, instance: Works(kernel).surround(state, instance))
    kernel.providers.register("notices", _notices_sections, order=NOTICES_ORDER)
    kernel.open_observers.append(_begin)


def _begin(kernel: Kernel, session: str, opened: Opened) -> None:
    attend(kernel, session)


def _notices_sections(kernel: Kernel, session: str, scope: Scope) -> Iterator[Section]:
    """Count the notices in the project entry and list them in the entry of their instance."""
    notices = Notices(kernel.database)
    if scope.kind == "project" and scope.requested:
        counts = notices.counts(scope.project)
        if counts:
            yield Section("counts", "## Notices\n\nNotes changed that notes of these instances rely on; "
                          "`notices <instance>` lists them.\n\n"
                          + "\n".join(f"- `{address}` — {count}" for address, count in counts.items()))
    elif scope.kind == "instance" and scope.instance is not None:
        pending = notices.pending(scope.project, scope.instance)
        if pending:
            address = scope.instance.address
            lines = [f"- {item['text']}" for item in pending[:_MAX_SHOWN]]
            if len(pending) > _MAX_SHOWN:
                lines.append(f"- {len(pending) - _MAX_SHOWN} more; `notices {address}` lists all")
            yield Section("list", "## Notices\n\nThese notes got new texts. Check whether the notes that rely on them "
                          f"are still right, then run `notices {address} --ack`.\n\n" + "\n".join(lines))


def _wait(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    seconds = args.get("timeout", _DEFAULT_SECONDS)
    deadline = time.monotonic() + seconds
    if "paths" not in args:
        return wait_for_news(kernel, session_key(session), args.get("instance"), seconds, deadline)
    if "instance" not in args:
        raise KernelError("invalid_request", "Name the instance of the notes too.")
    key, log = session_key(session) if session is not None else None, ChangeLog(kernel.database)
    storage = open_storage(kernel)
    instance = storage.project.instance(args["instance"])
    known = storage.maps.of(instance)
    ids = [known.files[known.locate(note)].id for note in args["paths"]]
    with reporting(kernel, instance.path, ids):
        with changing(kernel, {}) as storage:
            instance = storage.project.instance(args["instance"])
            notes = [watch(storage, instance, note) for note in args["paths"]]
        if key is not None:
            attend(kernel, key)
        kernel.stop_if_cancelled()
        # What was registered since the last call must not be missed between two calls.
        for note in notes:
            missed = log.unseen(key, instance.path, note.path, note.id)
            if missed:
                return {**tokened(kernel, key, _together(list(missed.values())), missed), "timed_out": False}
    while (found := wait_for_change(kernel.root, notes, deadline, kernel.stop_if_cancelled)) is not None:
        answer, told = _look(kernel, key, instance.path, found)
        if answer["changed"]:
            return {**tokened(kernel, key, answer, told), "timed_out": False}
    return {**nothing(args["instance"]), "effects": [], "timed_out": True,
            "text": f"None of these files changed within {seconds:g} seconds."}


def _look(kernel: Kernel, session: str | None, folder: str, note: Watched) -> tuple[dict[str, Any], Collection[int]]:
    """Take a change that was noticed into the map as far as its rule allows."""
    kernel.stop_if_cancelled()
    with reporting(kernel, folder, [note.id]):
        return _report(kernel, session, folder, note.path,
                       lambda storage: observe(storage, storage.project.instance(note.instance), note.id, note))


def _report(kernel: Kernel, session: str | None, folder: str, path: str,
            look: Callable[[StorageService], Observed]) -> tuple[dict[str, Any], Collection[int]]:
    """Tell a session about a file: what others registered that it has not seen, and what is new.

    Return the answer and the numbers of the reports in it. An edit that this call has just registered is not
    its own work: it is in the log for every session, its own included, until the answer is confirmed.
    """
    log, published = ChangeLog(kernel.database), {}
    with kernel.unattributed(), changing(kernel, published) as storage:
        seen = look(storage)
    answer = _answer(seen.result, published.get("effects", []))
    kernel.stop_if_cancelled()
    missed = log.unseen(session, folder, path, answer["id"])
    # The log has this edit too, and without one the last look only confirms what the log tells in more detail.
    known = seen.taken or answer["registered"] or not answer["changed"]
    reports = list(missed.values())
    if reports and known:
        failed = failures(answer["effects"])
        reports[-1] = {**reports[-1], "effects": [*reports[-1]["effects"], *failed],
                       "text": "\n\n".join([reports[-1]["text"], *failure_texts(failed)])}
        return _together(reports), missed
    return _together([*reports, answer]), missed


def _answer(seen: dict[str, Any], effects: list[dict[str, Any]]) -> dict[str, Any]:
    result = {**seen, "effects": effects}
    return {**result, "text": change_text(result)}


def _together(reports: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Join reports about one file; the fields of the last one say how it is now."""
    diffs = [report["diff"] for report in reports if report["diff"]]
    return {**reports[-1], "effects": [effect for report in reports for effect in report["effects"]],
            "diff": "".join(diffs) or reports[-1]["diff"],
            "text": "\n\n".join(report["text"] for report in reports if report["text"])}


def _notices(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    project = kernel.project()
    instance = project.instance(args["instance"])
    notices, acknowledge = Notices(kernel.database), args.get("ack", False)
    listed = notices.acknowledge(project, instance) if acknowledge else notices.pending(project, instance)
    # Acknowledged notices are gone afterwards, so all of them are given.
    shown = {"notices": listed} if acknowledge else cut("notices", listed, args)
    return {"instance": instance.address, **shown, "acknowledged": acknowledge}


COMMANDS: tuple[Command, ...] = (
    Command("wait", "Wait for the next change of the named notes, or without names for the next event the session is "
            "bound to, and get what happened.",
            arguments({
                "instance": text("Address of the instance with the notes, or whose events count; without it all that "
                                 "the session is bound to."),
                "paths": {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": r"\S"},
                          "description": "Registered notes: paths in the instance, or ids."},
                "timeout": {"type": "number", "exclusiveMinimum": 0, "maximum": _MAX_SECONDS,
                            "default": _DEFAULT_SECONDS,
                            "description": f"Seconds to wait; {_DEFAULT_SECONDS} by default."},
            }), _wait, positional=("instance", "paths")),
    Command("notices", "List the changed notes that notes of an instance rely on.",
            arguments({"instance": text("Address of the instance."),
                       "ack": flag("Also remove them, once the notes were checked."), **paging(of="notices")},
                      ["instance"]), _notices,
            positional=("instance",)),
)
