"""Commands about what a session is bound to, and what reaches it because of that."""

from __future__ import annotations

from contextlib import ExitStack, contextmanager
from typing import TYPE_CHECKING, Any, Collection, Iterable, Iterator, Mapping, Sequence

from ..context.providers import Scope, Section
from ..errors import KernelError
from ..hooks.arrivals import notice_arrivals
from ..hooks.changelog import ChangeLog, Event
from ..hooks.feed import Bound, Feed
from ..hooks.following import Following
from ..hooks.news import attend
from ..hooks.recorder import MISSING, Recorder
from ..hooks.rules import effective_rule, has_rules
from ..hooks.signals import signal
from ..hooks.texts import change_text, failure_texts, failures, news_text
from ..hooks.wait import observe, place_of, stamps, wait_for_stir
from ..hooks.works import Works
from ..io.content import read_content
from ..io.files import project_lock, task_lock
from ..io.paths import join
from ..io.store import session_key
from ..sessions.homes import settle_home
from ..storage.api import StorageService
from .base import Command, arguments, flag, text
from .limits import cut, paging
from .storage import ATTENTION_ORDER, changing, open_storage

if TYPE_CHECKING:
    from ..api import Kernel


FOLLOWING_ORDER = ATTENTION_ORDER + 30


def setup(kernel: Kernel) -> None:
    """Join the kernel: the entry of an instance where events are likely says how to hear of them."""
    kernel.providers.register("following", _section, order=FOLLOWING_ORDER)


def _section(kernel: Kernel, session: str, scope: Scope) -> Iterator[Section]:
    instance = scope.instance
    if scope.kind != "instance" or instance is None:
        return
    content = scope.storage.maps.all().get(instance.address)  # Absent when the map cannot be read.
    if not (instance.extension.programs or (content is not None and has_rules(kernel.core, instance, content))):
        return
    if not any(item.kind == "follow" for item in Following(kernel.database).of_session(session)
               if item.instance == instance.path):
        yield Section("how", f"Nobody tells you what happens here meanwhile. `follow {instance.address}` changes that; "
                      "run it when the person wants you to work with this instance.")


@contextmanager
def reporting(kernel: Kernel, folder: str, notes: Iterable[str]) -> Iterator[None]:
    """Let one command at a time notice, register and report changes of these notes, given by id.

    Taken before the project lock. Otherwise a second session could find an edit registered whose
    report is not in the log yet, because the hooks of the first session are still running.
    """
    with ExitStack() as held:
        # Always in the same order, so that two commands never wait for each other.
        for note in sorted(set(notes)):
            held.enter_context(task_lock(kernel.root, "report", folder, note))
        yield


def tokened(kernel: Kernel, session: str | None, answer: dict[str, Any], told: Collection[int]) -> dict[str, Any]:
    """Add the token that confirms the reports in an answer."""
    if session is None or not told:
        return answer
    return {**answer, "token": ChangeLog(kernel.database).prepare(session, told)}


def _listed(kernel: Kernel, session: str) -> dict[str, Any]:
    def describe(item: Bound) -> dict[str, Any]:
        node = {"instance": item.instance.address, "why": item.binding.kind}
        return {**node, **({"note": item.note, "path": item.path} if item.note else
                           {"work": item.binding.target} if item.binding.kind == "work" else {})}
    return {"bound": [describe(item) for item in Feed(kernel, session, open_storage(kernel)).bound()]}


def _follow(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    key = session_key(session)
    attend(kernel, key)
    if "instance" in args:
        storage = open_storage(kernel)
        instance = storage.project.instance(args["instance"])
        # What is there already is no news.
        with project_lock(kernel.root):
            settle_home(kernel, instance, storage.maps.of(instance))
            Works(kernel).notice(kernel.open_state(storage), instance)
        notice_arrivals(kernel, storage, instance)
        if Following(kernel.database).follow(key, instance.path, ChangeLog(kernel.database).last()):
            signal(kernel.root, [key])
    return _listed(kernel, key)


def _unfollow(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    key = session_key(session)
    with project_lock(kernel.root):
        folder = kernel.project().path_of(args["instance"])
        ChangeLog(kernel.database).drop_kept(key, folder)
        changed = Following(kernel.database).unfollow(key, folder)
    if changed:
        signal(kernel.root, [key])
    return {"changed": changed, **_listed(kernel, key)}


def _watchlist(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    key = session_key(session)
    attend(kernel, key)
    feed = Feed(kernel, key, open_storage(kernel))
    paths = feed.watched()
    return {**({"paths": paths} if args.get("all") else cut("paths", paths, args)), "declared_in": feed.declared_in()}


def _look(kernel: Kernel, folder: str, note: str) -> list[dict[str, Any]]:
    """Take a change that somebody made to a file of a note into the map if it has a rule, and report it.

    Return what failed after the change was saved.
    """
    result: dict[str, Any] = {}
    with reporting(kernel, folder, [note]), kernel.unattributed():
        with changing(kernel, result) as storage:
            instance = next((item for item in storage.project.instances.values() if item.path == folder), None)
            if instance is None or note not in storage.maps.of(instance).paths:
                return []
            seen = observe(storage, instance, note).result
        if seen["changed"] and not seen["registered"]:
            text, path = read_content(kernel.root, join(folder, seen["path"])), seen["path"]
            rule = effective_rule(kernel.core, instance, storage.maps.of(instance), path)
            report = {**seen, "effects": []}
            Recorder(kernel).saved(instance, path, note, rule, MISSING if text is None else text.digest,
                                   {**report, "text": change_text(report)})
    return failures(result.get("effects", []))


def _edited(kernel: Kernel, session: str | None, storage: StorageService, path: str | None) -> set[tuple[str, str]]:
    """Find the notes to look at: the one that was named, and those the session hears of that were edited."""
    found = set()
    if path is not None and (place := place_of(storage.project, path)) is not None:
        instance, inner = place
        content = storage.maps.all().get(instance.address)  # A damaged map must not keep other news back.
        entry = content.files.get(inner) if content is not None else None
        if entry is not None:
            found.add((instance.path, entry.id))
    if session is not None:
        found |= {(item.instance.path, item.note) for item in Feed(kernel, session, storage).notes()
                  if storage.file_state(item.instance, item.path) != "unchanged"}
    return found


def _gather(kernel: Kernel, session: str | None, path: str | None = None,
            instance: str | None = None) -> tuple[dict[int, Event], list[dict[str, Any]]]:
    """Notice what happened outside. Return what the session has to hear, by number, and what failed meanwhile."""
    storage = open_storage(kernel)
    if session is not None:
        # Keep what this first check finds available to a later wait for the named note.
        attend(kernel, session)
    failed = [item for folder, note in sorted(_edited(kernel, session, storage, path))
              for item in _look(kernel, folder, note)]
    if session is None:
        return {}, failed
    feed = Feed(kernel, session, open_storage(kernel))
    feed.notice()
    kernel.stop_if_cancelled()
    return feed.news(instance), failed


def _told(kernel: Kernel, session: str | None, news: Mapping[int, Event],
          failed: Sequence[dict[str, Any]] = ()) -> dict[str, Any]:
    reports = [event.report for event in news.values()]
    text = "\n\n".join([*failure_texts(failed), *([news_text(reports)] if reports else [])])
    return tokened(kernel, session, {"changed": bool(reports), "reports": reports, "text": text,
                                     **({"effects": list(failed)} if failed else {})}, news.keys())


def _changed(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    key = session_key(session) if session is not None else None
    return _told(kernel, key, *_gather(kernel, key, args["path"]))


def wait_for_news(kernel: Kernel, session: str, address: str | None, seconds: float, deadline: float) -> dict[str, Any]:
    """Wait for the next event the session is bound to, in one instance or in all."""
    storage = open_storage(kernel)
    folder = storage.project.instance(address).path if address is not None else None
    feed = Feed(kernel, session, storage)
    if not feed.bound(folder) and not feed.news(folder):
        where = f" in {address}" if address else ""
        raise KernelError("nothing_followed", f"This session is bound to nothing{where}, so no event would end the "
                          "wait. `follow <instance>` binds it, or name the notes to wait for.",
                          **({"instance": address} if address else {}))

    def watched() -> list[str]:
        feed = Feed(kernel, session, open_storage(kernel))
        return [*(item["path"] for item in feed.watched()), *feed.declared_in()]
    while True:
        paths = watched()
        before = stamps(paths)
        news, failed = _gather(kernel, session, instance=folder)
        if news or failed:
            return {**_told(kernel, session, news, failed), "timed_out": False}
        if not wait_for_stir(paths, before, deadline, kernel.stop_if_cancelled):
            return {**_told(kernel, session, {}), "timed_out": True,
                    "text": f"Nothing happened within {seconds:g} seconds that this session is bound to."}


_INSTANCE = text("Address of the instance.")
COMMANDS: tuple[Command, ...] = (
    Command("follow", "Hear of what others do in an instance: changes of files with a change rule, new files in "
            "folders with one, and works. Not needed for a note this session wrote or a work it carries: those "
            "report to it already. Without an instance, list what this session is bound to and why.",
            arguments({"instance": _INSTANCE}), _follow, positional=("instance",)),
    Command("unfollow", "End everything that binds this session to an instance.",
            arguments({"instance": _INSTANCE}, ["instance"]), _unfollow, positional=("instance",)),
    Command("watchlist", "List the files that tell of what this session is bound to, and those that declare it. "
            "Wrappers watch them while a session is open.",
            arguments({"all": flag("Give the whole list, for a wrapper."), **paging(of="files")}), _watchlist),
    Command("changed", "Tell that a file was saved: get everything new that this session is bound to. An edit of a "
            "file with a change rule is registered, whoever asks.",
            arguments({"path": text("The file, absolute or relative to the project.")}, ["path"]), _changed,
            positional=("path",)),
)
