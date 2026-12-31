"""Commands about changes: waiting for one, watching files, and notices for notes that rely on others."""

from __future__ import annotations

from contextlib import ExitStack, contextmanager
import time
from typing import TYPE_CHECKING, Any, Callable, Collection, Iterable, Iterator, Sequence

from ..context.providers import Opened, Scope, Section
from ..hooks.changelog import ChangeLog
from ..hooks.effects import HookObserver
from ..hooks.rules import declarations, watchlist
from ..hooks.texts import change_text
from ..hooks.wait import Observed, Watched, nothing, observe, place_of, wait_for_change, watch
from ..io.files import task_lock
from ..io.store import session_key
from ..sessions.notices import Notices
from ..storage.api import Change, StorageService
from .base import Command, arguments, flag, text
from .limits import cut, paging
from .storage import ATTENTION_ORDER, changing, open_storage

if TYPE_CHECKING:
    from ..api import Kernel

NOTICES_ORDER = ATTENTION_ORDER + 10
_DEFAULT_SECONDS = 600
_MAX_SECONDS = 3600
_MAX_SHOWN = 10


def setup(kernel: Kernel) -> None:
    """Join the kernel: every registered change makes notices and fires hooks, entries show the notices,
    and a session follows changes since it opened something."""
    def notify_dependents(changes: Sequence[Change]) -> tuple[()]:
        Notices(kernel.database).add(changes)
        return ()

    kernel.change_observers += [notify_dependents, HookObserver(kernel)]
    kernel.rename_observers.append(lambda project, names: Notices(kernel.database).rename(project, names))
    kernel.providers.register("notices", _notices_sections, order=NOTICES_ORDER)
    kernel.open_observers.append(_follow)


def _follow(kernel: Kernel, session: str, opened: Opened) -> None:
    ChangeLog(kernel.database).begin(session)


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


def _watchlist(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    storage = open_storage(kernel)
    if session is not None:
        ChangeLog(kernel.database).begin(session_key(session))
    paths = watchlist(storage)
    return {**({"paths": paths} if args.get("all") else cut("paths", paths, args)),
            "declared_in": declarations(storage.project)}


@contextmanager
def _reporting(kernel: Kernel, folder: str, notes: Iterable[str]) -> Iterator[None]:
    """Let one command at a time notice, register and log changes of these notes, given by id.

    Taken before the project lock. Otherwise a second session could find an edit registered whose
    report is not in the log yet, because the hooks of the first session are still running.
    """
    with ExitStack() as held:
        # Always in the same order, so that two commands never wait for each other.
        for note in sorted(set(notes)):
            held.enter_context(task_lock(kernel.root, "report", folder, note))
        yield


def _changed(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    storage = open_storage(kernel)
    place = place_of(storage.project, args["path"])
    if place is None:
        return _answer(nothing(), [])
    key = session_key(session) if session is not None else None
    instance, path = place
    note = storage.maps.of(instance).files.get(path)
    with _reporting(kernel, instance.path, [note.id] if note else []):
        def look(storage: StorageService) -> Observed:
            entry = storage.maps.of(instance).files.get(path)
            return observe(storage, instance, entry.id) if entry else Observed(nothing(instance.address, path))
        return _tokened(kernel, key, *_report(kernel, key, instance.path, path, look))


def _wait(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    seconds = args.get("timeout", _DEFAULT_SECONDS)
    deadline = time.monotonic() + seconds
    key, log = session_key(session) if session is not None else None, ChangeLog(kernel.database)
    storage = open_storage(kernel)
    instance = storage.project.instance(args["instance"])
    known = storage.maps.of(instance)
    ids = [known.files[known.locate(note)].id for note in args["paths"]]
    with _reporting(kernel, instance.path, ids):
        with changing(kernel, {}) as storage:
            instance = storage.project.instance(args["instance"])
            notes = [watch(storage, instance, note) for note in args["paths"]]
        if key is not None:
            log.begin(key)
        kernel.stop_if_cancelled()
        # What was registered since the last call must not be missed between two calls.
        for note in notes:
            missed = log.unseen(key, instance.path, note.path, note.id)
            if missed:
                return {**_tokened(kernel, key, _together(list(missed.values())), missed), "timed_out": False}
    while (found := wait_for_change(kernel.root, notes, deadline, kernel.stop_if_cancelled)) is not None:
        answer, told = _look(kernel, key, instance.path, found)
        if answer["changed"]:
            return {**_tokened(kernel, key, answer, told), "timed_out": False}
    return {**nothing(args["instance"]), "effects": [], "timed_out": True,
            "text": f"None of these files changed within {seconds:g} seconds."}


def _look(kernel: Kernel, session: str | None, folder: str, note: Watched) -> tuple[dict[str, Any], Collection[int]]:
    """Take a change that was noticed into the map as far as its rule allows."""
    kernel.stop_if_cancelled()
    with _reporting(kernel, folder, [note.id]):
        return _report(kernel, session, folder, note.path,
                       lambda storage: observe(storage, storage.project.instance(note.instance), note.id, note))


def _report(kernel: Kernel, session: str | None, folder: str, path: str,
            look: Callable[[StorageService], Observed]) -> tuple[dict[str, Any], Collection[int]]:
    """Tell a session about a file: what others registered that it has not seen, and what is new.

    Return the answer and the numbers of the reports in it. An edit that this call has just registered is
    in the log for every session, its own included, until the answer is confirmed.
    """
    log, published = ChangeLog(kernel.database), {}
    with changing(kernel, published) as storage:
        seen = look(storage)
    answer = _answer(seen.result, published.get("effects", []))
    if seen.taken:
        log.add(folder, path, answer["id"], answer)
    kernel.stop_if_cancelled()
    missed = log.unseen(session, folder, path, answer["id"])
    # The log has this edit too, and without one the last look only confirms what the log tells in more detail.
    known = seen.taken or answer["registered"] or not answer["changed"]
    reports = list(missed.values())
    return _together(reports if reports and known else [*reports, answer]), missed


def _tokened(kernel: Kernel, session: str | None, answer: dict[str, Any], told: Collection[int]) -> dict[str, Any]:
    """Add the token that confirms the reports in an answer."""
    if session is None or not told:
        return answer
    return {**answer, "token": ChangeLog(kernel.database).prepare(session, told)}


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
    Command("wait", "Wait until somebody changes one of the notes, and get the difference. Every session that "
            "waits for a note or watches it is told about an edit.",
            arguments({
                "instance": text("Address of the instance with the notes."),
                "paths": {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": r"\S"},
                          "description": "Registered notes: paths in the instance, or ids."},
                "timeout": {"type": "number", "exclusiveMinimum": 0, "maximum": _MAX_SECONDS,
                            "default": _DEFAULT_SECONDS,
                            "description": f"Seconds to wait; {_DEFAULT_SECONDS} by default."},
            }, ["instance", "paths"]), _wait, positional=("instance", "paths")),
    Command("watchlist", "List the files that have a change rule and the files that declare such rules. Wrappers "
            "watch them while a session is open.",
            arguments({"all": flag("Give the whole list, for a wrapper."), **paging(of="files")}), _watchlist),
    Command("changed", "Tell that a file was saved: get the difference and what its change rule does.",
            arguments({"path": text("The file, absolute or relative to the project.")}, ["path"]), _changed,
            positional=("path",)),
    Command("notices", "List the changed notes that notes of an instance rely on.",
            arguments({"instance": text("Address of the instance."),
                       "ack": flag("Also remove them, once the notes were checked."), **paging(of="notices")},
                      ["instance"]), _notices,
            positional=("instance",)),
)
