"""Commands about changes: waiting for one, watching files, and notices for notes that rely on others."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any, Iterator

from ..context.providers import Scope, Section
from ..hooks.effects import HookObserver
from ..hooks.rules import watchlist
from ..hooks.texts import change_text
from ..hooks.wait import Watched, nothing, observe, place_of, wait_for_change, watch
from ..sessions.notices import Notices
from ..storage.service import Change
from .base import Command, arguments, flag, text
from .storage import ATTENTION_ORDER, changing, open_storage

if TYPE_CHECKING:
    from ..api import Kernel

NOTICES_ORDER = ATTENTION_ORDER + 10
_DEFAULT_SECONDS = 600
_MAX_SECONDS = 3600
_MAX_SHOWN = 10


def setup(kernel: Kernel) -> None:
    """Join the kernel: every registered change makes notices and fires hooks, and entries show the notices."""
    def notify_dependents(change: Change) -> None:
        Notices(kernel.database).add(change)

    kernel.change_observers += [notify_dependents, HookObserver(kernel)]
    kernel.providers.register("notices", _notices_sections, order=NOTICES_ORDER)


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
            yield Section("list", "## Notices\n\nCheck whether the notes named last still hold, then run "
                          f"`notices {address} --ack`.\n\n" + "\n".join(lines))


def _watchlist(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    return {"paths": watchlist(open_storage(kernel))}


def _changed(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    with changing(kernel, result) as storage:
        place = place_of(storage.project, args["path"])
        if place is None:
            seen = nothing()
        else:
            instance, path = place
            entry = storage.maps.of(instance).files.get(path)
            seen = observe(storage, instance, entry.id) if entry else nothing(instance.address, path)
    return _answer(seen, result)


def _answer(seen: dict[str, Any], published: dict[str, Any]) -> dict[str, Any]:
    result = {**seen, "effects": published.get("effects", [])}
    return {**result, "text": change_text(result)}


def _wait(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    seconds = args.get("timeout", _DEFAULT_SECONDS)
    deadline = time.monotonic() + seconds
    with changing(kernel, {}) as storage:
        instance = storage.project.instance(args["instance"])
        notes = [watch(storage, instance, note) for note in args["paths"]]
    while (found := wait_for_change(kernel.root, notes, deadline)) is not None:
        answer = _look(kernel, found)
        if answer["changed"]:
            return {**answer, "timed_out": False}
    return {**nothing(args["instance"]), "effects": [], "timed_out": True,
            "text": f"None of these files changed within {seconds:g} seconds."}


def _look(kernel: Kernel, note: Watched) -> dict[str, Any]:
    """Take a change that was noticed into the map as far as its rule allows."""
    result: dict[str, Any] = {}
    with changing(kernel, result) as storage:
        seen = observe(storage, storage.project.instance(note.instance), note.id, note)
    return _answer(seen, result)


def _notices(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    project = kernel.project()
    instance = project.instance(args["instance"])
    notices, acknowledge = Notices(kernel.database), args.get("ack", False)
    listed = notices.acknowledge(project, instance) if acknowledge else notices.pending(project, instance)
    return {"instance": instance.address, "notices": listed, "acknowledged": acknowledge}


COMMANDS: list[Command] = [
    Command("wait", "Wait until somebody changes one of the notes, and get the difference.",
            arguments({
                "instance": text("Address of the instance with the notes."),
                "paths": {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": r"\S"},
                          "description": "Registered notes: paths in the instance, or ids."},
                "timeout": {"type": "number", "exclusiveMinimum": 0, "maximum": _MAX_SECONDS,
                            "description": f"Seconds to wait; {_DEFAULT_SECONDS} by default."},
            }, ["instance", "paths"]), _wait, positional=("instance", "paths")),
    Command("watchlist", "List the files that have a change rule. Wrappers watch them while a session is open.",
            arguments({}), _watchlist),
    Command("changed", "Tell that a file was saved: get the difference and what its change rule does.",
            arguments({"path": text("The file, absolute or relative to the project.")}, ["path"]), _changed,
            positional=("path",)),
    Command("notices", "List the changed notes that notes of an instance rely on.",
            arguments({"instance": text("Address of the instance."),
                       "ack": flag("Also remove them, once the notes were checked.")}, ["instance"]), _notices,
            positional=("instance",)),
]
