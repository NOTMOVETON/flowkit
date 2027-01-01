"""Commands about the state of instances: works, records and documents."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator, Mapping

from ..context.providers import Opened, Scope, Section
from ..context.works import works_sections
from ..errors import KernelError
from ..hooks.works import take_up
from ..io.files import project_lock, read_text, write_text
from ..io.store import session_key
from ..project.tree import Instance, Project, load_project
from ..state.api import ACTIVE, Part, SessionMemory, StateService, find_part, move_memory, parts_of
from .base import Command, arguments, flag, text
from .closed_works import ClosedWorks
from .limits import page, paging
from .merging import merge_versions
from .project import GIT_HINT
from .storage import open_storage

if TYPE_CHECKING:
    from ..api import Kernel

WORKS_ORDER = 200
GIT_ORDER = 290


def setup(kernel: Kernel) -> None:
    """Join the entries, the texts that show state, the storage of editions, the opening of skills and
    the search in closed works."""
    def state_of(project: Project) -> StateService:
        return kernel.open_state(kernel.open_storage(project))

    kernel.providers.register("state", works_sections, order=WORKS_ORDER, handles_work=True)
    kernel.providers.register("git", _git_section, order=GIT_ORDER)
    kernel.providers.register_state_reader(_read_for_text)
    kernel.reference_sources.append(lambda project: state_of(project).held_refs())
    kernel.reference_rewriters.append(lambda project, change: state_of(project).rewrite_refs(change))
    kernel.open_observers.append(_begin_work)
    kernel.folder_observers.append(lambda old, new: move_memory(kernel.database, old, new))
    kernel.search_parts.sources.setdefault(ClosedWorks.name, ClosedWorks(kernel.open_state))


def _git_section(kernel: Kernel, session: str, scope: Scope) -> Iterator[Section]:
    """Tell in the project entry that git merges the files of FlowKit without its help here."""
    if scope.kind == "project" and scope.state.driver_missing():
        yield Section("driver", f"## Git needs a setup\n\n{GIT_HINT}")


def _read_for_text(state: StateService, instance: Instance, item: str) -> Any:
    part, rest = find_part(instance, item)
    return state.read_item(part, rest)


def _begin_work(kernel: Kernel, session: str, opened: Opened) -> None:
    """Note in the work which skill was opened for it."""
    if opened.skill is None or opened.skill.instance is None or opened.work is None:
        return
    with project_lock(kernel.root):
        state = kernel.open_state(open_storage(kernel))
        part = state.works_part(opened.skill.instance, opened.work)
        with kernel.changing_state(state, part.instance):
            state.begin(part, opened.work, opened.skill.name)
            if state.live_work(part, opened.work)["status"] == ACTIVE:
                take_up(kernel, session, part.instance.path, f"{part.name}.{opened.work}", alone=False)
    state.memory(session).enter(part, opened.work)


def _show(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    state = kernel.open_state(kernel.open_storage())
    instance = state.storage.project.instance(args["instance"])
    memory = state.memory(session)
    if "target" not in args:
        parts = parts_of(instance)
        return {"instance": instance.address, **_contents(state, memory, parts, args)}
    part, rest = find_part(instance, args["target"])
    if not rest:
        return {"instance": instance.address, **_contents(state, memory, {part.name: part}, args)}
    path = tuple(rest.split("."))
    value = state.read_item(part, rest)
    holds_works = state.kinds[part.kind].closes
    if value is None and holds_works:
        value = state.closed(part).get(rest)
    elif value is not None:
        memory.show(part, {path: value})
    if value is None:
        raise KernelError("unknown_record", f"{part.name} has no {rest!r}.", part=part.name, record=rest)
    works = [(part, path[0])] if holds_works else []
    return {"instance": instance.address, "state": {args["target"]: value}, **_elsewhere(memory, works)}


def _contents(state: StateService, memory: SessionMemory, parts: Mapping[str, Part],
              args: dict[str, Any]) -> dict[str, Any]:
    """Show whole parts, but of many works or records only a page. Only what is shown counts as seen."""
    contents, counts, works = {}, {}, []
    for name, part in parts.items():
        content, kind = state.read(part), state.kinds[part.kind]
        shown = dict(page(list(content.items()), args)) if kind.record else content
        if len(shown) < len(content):
            counts[name] = len(content)
            memory.show(part, {(key,): value for key, value in shown.items()})
        else:
            memory.show(part, {(): content})
        contents[name] = shown
        works += [(part, key) for key in shown] if kind.closes else []
    return {"state": contents, **({"counts": counts} if counts else {}), **_elsewhere(memory, works)}


def _elsewhere(memory: SessionMemory, works: list[tuple[Part, str]]) -> dict[str, list[str]]:
    """Name the works that another session has touched recently."""
    touched = memory.elsewhere() if works else set()
    names = [f"{part.name}.{name}" for part, name in works if (part.instance.path, part.name, name) in touched]
    return {"open_in_another_session": names} if names else {}


def _set(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    if ("changes" in args) == args.get("remove", False):
        raise KernelError("invalid_request", "Give either changes, such as <field>=<value>, or remove.")
    # Without a session nobody could tell which values were seen before they are replaced.
    key = session_key(session)
    with project_lock(kernel.root):
        state = kernel.open_state(open_storage(kernel))
        part, record = find_part(state.storage.project.instance(args["instance"]), args["target"])
        holds_works = state.kinds[part.kind].closes
        with kernel.changing_state(state, part.instance):
            result = (state.update(key, part, record or None, args["changes"]) if "changes" in args
                      else state.remove(key, part, record or None))
            works = state.read(part) if holds_works else {}
            if record in works and works[record]["status"] == ACTIVE and any(
                    change.partition("=")[0] == "status" for change in args.get("changes", ())):
                take_up(kernel, key, part.instance.path, f"{part.name}.{record}", alone=True)
    memory = state.memory(key)
    if holds_works:
        (memory.enter if record in works else memory.leave)(part, record)
    return {"instance": args["instance"], "target": args["target"], **result,
            **(_elsewhere(memory, [(part, record)]) if record in works else {})}


def _work_of(kernel: Kernel, args: dict[str, Any]) -> tuple[StateService, Part, str]:
    """Resolve ``<instance> <part>.<name>`` for commands that only works have."""
    state = kernel.open_state(open_storage(kernel))
    part, name = find_part(state.storage.project.instance(args["instance"]), args["target"])
    if not state.kinds[part.kind].closes or not name:
        raise KernelError("invalid_request", f"Name a work, for example works.<name>, not {args['target']!r}.",
                          target=args["target"])
    return state, part, name


def _check_session(session: str | None) -> None:
    """Refuse a malformed key before anything is written; a command that only remembers may go without one."""
    if session is not None:
        session_key(session)


def _reopen(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    _check_session(session)
    with project_lock(kernel.root):
        state, part, name = _work_of(kernel, args)
        with kernel.changing_state(state, part.instance):
            done = state.reopen(part, name)
    memory = state.memory(session)
    memory.show(part, {(name,): done.record})
    memory.enter(part, name)
    return {"instance": args["instance"], "target": args["target"], "status": "reopened", "fields": done.record,
            **({"dropped_fields": done.dropped} if done.dropped else {}),
            **({"deleted_editions": done.released} if done.released else {})}


def _move(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    _check_session(session)
    with project_lock(kernel.root):
        state, part, name = _work_of(kernel, args)
        other = args["other"].removeprefix(f"{part.name}.")
        order = state.move(part, name, other, after=args["place"] == "after")
    state.memory(session).enter(part, name)
    return {"instance": args["instance"], "target": args["target"], "order": order}


def _merge_file(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    def open_state(root: Path) -> StateService:
        return kernel.open_state(kernel.open_storage(load_project(root, kernel.store, kernel.approvals)))

    state, files = merge_versions(Path.cwd(), {name: args[name] for name in ("base", "ours", "theirs")},
                                  args["path"], kernel.approvals, open_state)
    texts = {name: read_text(*file) for name, file in files.items()}
    take = args.get("take")
    merged = state.merge_texts(texts["base"], texts["ours"], texts["theirs"], Path.cwd() / args["path"], take or "ours")
    if merged.text != texts["ours"]:
        write_text(*files["ours"], merged.text)
    conflicts = [conflict.as_dict() for conflict in merged.conflicts]
    if conflicts and take is None:
        raise KernelError("merge_conflict", f"Both sides changed {', '.join(item['field'] for item in conflicts)} in "
                          f"{args['path']}. Everything else is merged and these fields keep our values. Set them to "
                          "what is right, or repeat with take.", path=args["path"], conflicts=conflicts)
    return {"path": args["path"], **({"taken": take, "resolved": conflicts} if conflicts else {})}


def _setup_git(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    with project_lock(kernel.root):
        return kernel.open_state(kernel.open_storage()).setup_git()


_INSTANCE = text("Address of the instance.")
_WORK = text("The work: works.<name>.")

COMMANDS: tuple[Command, ...] = (
    Command("state", "Show the state of an instance: its works and other parts, or one record.",
            arguments({"instance": _INSTANCE,
                       "target": text("<part>, or <part>.<record>. A closed work is found by its name too."),
                       **paging(of="works or records of each part")},
                      ["instance"]), _show, positional=("instance", "target")),
    Command("set", "Change fields of a work, a record or a document, all or none. Creates what does not exist.",
            arguments({"instance": _INSTANCE, "target": text("<part>.<record>, or <part> for a single document."),
                       "changes": {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": "="},
                                   "description": "Needed unless the record is removed. field=value, field+=item and "
                                   "field-=item for lists, field= to clear. A value is plain text, taken as it is; only a quoted value, [list], "
                                   "{mapping}, number, true, false or null is read as YAML. In a document a field may "
                                   "be a dotted path. status=done or cancelled closes a work."},
                       "remove": flag("Remove the whole record. Works are closed instead.")},
                      ["instance", "target"]), _set, positional=("instance", "target", "changes")),
    Command("reopen", "Move a closed work back from the archive.",
            arguments({"instance": _INSTANCE, "target": _WORK}, ["instance", "target"]), _reopen,
            positional=("instance", "target")),
    Command("move", "Put a work before or after another one with the same parent.",
            arguments({"instance": _INSTANCE, "target": _WORK,
                       "place": {"type": "string", "enum": ["before", "after"], "description": "before or after."},
                       "other": text("The other work.")}, ["instance", "target", "place", "other"]), _move,
            positional=("instance", "target", "place", "other")),
    Command("merge-file", "For git: merge three versions of a map, state or archive file into the second.",
            arguments({"base": text("The common ancestor; empty if there was none."),
                       "ours": text("Our version; receives the result."), "theirs": text("Their version."),
                       "path": text("Path of the merged file, relative to the current folder."),
                       "take": {"type": "string", "enum": ["ours", "theirs"],
                                "description": "Settle fields changed on both sides with this version."}},
                      ["base", "ours", "theirs", "path"]), _merge_file, "tool", "optional",
            positional=("base", "ours", "theirs", "path")),
    Command("setup-git", "Let git merge the maps and state of this project. Repeat it after connecting instances.",
            arguments({}), _setup_git),
)
