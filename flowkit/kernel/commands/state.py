"""Commands about the state of instances: works, records and documents."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator, Mapping

from ..context.providers import Opened, Scope, Section
from ..context.works import works_part, works_sections
from ..errors import KernelError
from ..io.files import project_lock, read_text, write_text
from ..project.tree import Instance, load_project
from ..search.works import ClosedWorks
from ..sessions.store import session_key
from ..state.closing import move, read_archive, reopen
from ..state.driver import merge_versions
from ..state.git import driver_missing, setup_git
from ..state.held import held_refs, rewrite_refs
from ..state.kinds import read_item, read_part
from ..state.memory import Memory
from ..state.merge_files import merge_texts
from ..state.parts import Part, find_part, parts_of
from ..state.service import State, remove, update
from ..state.work_rules import begin
from .base import Command, arguments, flag, text
from .limits import page, paging
from .project import GIT_HINT
from .storage import open_storage

if TYPE_CHECKING:
    from ..api import Kernel

WORKS_ORDER = 200
GIT_ORDER = 290


def setup(kernel: Kernel) -> None:
    """Join the entries, the texts that show state, the storage of editions, the opening of skills and
    the search in closed works."""
    kernel.providers.register("state", works_sections, order=WORKS_ORDER, handles_work=True)
    kernel.providers.register("git", _git_section, order=GIT_ORDER)
    kernel.providers.register_state_reader(_read_for_text)
    kernel.reference_sources.append(held_refs)
    kernel.reference_rewriters.append(rewrite_refs)
    kernel.open_observers.append(_begin_work)
    kernel.search_parts.sources.setdefault(ClosedWorks.name, ClosedWorks())


def _git_section(kernel: Kernel, session: str, scope: Scope) -> Iterator[Section]:
    """Tell in the project entry that git merges the files of FlowKit without its help here."""
    if scope.kind == "project" and driver_missing(kernel.root):
        yield Section("driver", f"## Git needs a setup\n\n{GIT_HINT}")


def _read_for_text(kernel: Kernel, instance: Instance, item: str) -> Any:
    part, rest = find_part(instance, item)
    return read_item(kernel.root, part, rest)


def _begin_work(kernel: Kernel, session: str, opened: Opened) -> None:
    """Note in the work which skill was opened for it."""
    if opened.skill is None or opened.skill.instance is None or opened.work is None:
        return
    part = works_part(opened.skill.instance)
    with project_lock(kernel.root):
        state = State(open_storage(kernel))
        works = state.read(part)
        record = begin(works, read_archive(kernel.root, part.instance.places["archive"]), opened.work,
                       opened.skill.name)
        if record != works[opened.work]:
            state.write(part, {**works, opened.work: {**record, "updated": state.today}})
    Memory(kernel.database, session).enter(part, opened.work)


def _show(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    instance = kernel.project().instance(args["instance"])
    memory = Memory(kernel.database, session)
    if "target" not in args:
        parts = parts_of(instance)
        return {"instance": instance.address, **_contents(kernel, memory, parts, args)}
    part, rest = find_part(instance, args["target"])
    if not rest:
        return {"instance": instance.address, **_contents(kernel, memory, {part.name: part}, args)}
    path = tuple(rest.split("."))
    value = read_item(kernel.root, part, rest)
    if value is None and part.kind == "works":
        value = read_archive(kernel.root, instance.places["archive"]).get(rest)
    elif value is not None:
        memory.show(part, {path: value})
    if value is None:
        raise KernelError("unknown_record", f"{part.name} has no {rest!r}.", part=part.name, record=rest)
    works = [(part, path[0])] if part.kind == "works" else []
    return {"instance": instance.address, "state": {args["target"]: value}, **_elsewhere(memory, works)}


def _contents(kernel: Kernel, memory: Memory, parts: Mapping[str, Part], args: dict[str, Any]) -> dict[str, Any]:
    """Show whole parts, but of many works or records only a page. Only what is shown counts as seen."""
    contents, counts, works = {}, {}, []
    for name, part in parts.items():
        content = read_part(kernel.root, part)
        shown = content if part.kind == "document" else dict(page(list(content.items()), args))
        if len(shown) < len(content):
            counts[name] = len(content)
            memory.show(part, {(key,): value for key, value in shown.items()})
        else:
            memory.show(part, {(): content})
        contents[name] = shown
        works += [(part, key) for key in shown] if part.kind == "works" else []
    return {"state": contents, **({"counts": counts} if counts else {}), **_elsewhere(memory, works)}


def _elsewhere(memory: Memory, works: list[tuple[Part, str]]) -> dict[str, list[str]]:
    """Name the works that another session has touched recently."""
    touched = memory.elsewhere() if works else set()
    names = [f"{part.name}.{name}" for part, name in works if (part.instance.path, name) in touched]
    return {"open_in_another_session": names} if names else {}


def _set(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    if ("changes" in args) == args.get("remove", False):
        raise KernelError("invalid_request", "Give either changes, such as <field>=<value>, or remove.")
    # Without a session nobody could tell which values were seen before they are replaced.
    memory = Memory(kernel.database, session_key(session))
    with project_lock(kernel.root):
        state = State(open_storage(kernel))
        part, record = find_part(state.storage.project.instance(args["instance"]), args["target"])
        result = (update(state, memory, part, record or None, args["changes"]) if "changes" in args
                  else remove(state, memory, part, record or None))
        works = state.read(part) if part.kind == "works" else {}
    if part.kind == "works":
        (memory.enter if record in works else memory.leave)(part, record)
    return {"instance": args["instance"], "target": args["target"], **result,
            **(_elsewhere(memory, [(part, record)]) if record in works else {})}


def _work_of(kernel: Kernel, args: dict[str, Any]) -> tuple[State, Part, str]:
    """Resolve ``<instance> <part>.<name>`` for commands that only works have."""
    state = State(open_storage(kernel))
    part, name = find_part(state.storage.project.instance(args["instance"]), args["target"])
    if part.kind != "works" or not name:
        raise KernelError("invalid_request", f"Name a work, for example works.<name>, not {args['target']!r}.",
                          target=args["target"])
    return state, part, name


def _reopen(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    memory = Memory(kernel.database, session)
    with project_lock(kernel.root):
        state, part, name = _work_of(kernel, args)
        record, released = reopen(state, part, name)
    memory.show(part, {(name,): record})
    memory.enter(part, name)
    return {"instance": args["instance"], "target": args["target"], "status": "reopened", "fields": record,
            **({"deleted_editions": released} if released else {})}


def _move(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    memory = Memory(kernel.database, session)
    with project_lock(kernel.root):
        state, part, name = _work_of(kernel, args)
        other = args["other"].removeprefix(f"{part.name}.")
        order = move(state, part, name, other, after=args["place"] == "after")
    memory.enter(part, name)
    return {"instance": args["instance"], "target": args["target"], "order": order}


def _merge_file(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    files = merge_versions(Path.cwd(), {name: args[name] for name in ("base", "ours", "theirs")}, args["path"],
                           kernel.approvals, lambda root: load_project(root, kernel.store, kernel.approvals))
    texts = {name: read_text(*file) for name, file in files.items()}
    take = args.get("take")
    merged = merge_texts(texts["base"], texts["ours"], texts["theirs"], args["path"], take or "ours")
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
        return setup_git(kernel.project())


_INSTANCE = text("Address of the instance.")
_WORK = text("The work: works.<name>.")

COMMANDS: list[Command] = [
    Command("state", "Show the state of an instance: its works and other parts, or one record.",
            arguments({"instance": _INSTANCE,
                       "target": text("<part>, or <part>.<record>. A closed work is found by its name too."),
                       **paging(of="works or records of each part")},
                      ["instance"]), _show, positional=("instance", "target")),
    Command("set", "Change fields of a work, a record or a document, all or none. Creates what does not exist.",
            arguments({"instance": _INSTANCE, "target": text("<part>.<record>, or <part> for a single document."),
                       "changes": {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": "="},
                                   "description": "field=value, field+=item and field-=item for lists, field= to "
                                   "clear. A value is plain text, taken as it is; only a quoted value, [list], "
                                   "{mapping}, number, true, false or null is read as YAML. In a document a field may "
                                   "be a dotted path. status=done or cancelled closes a work."},
                       "remove": flag("Remove the whole record. Only for parts of the kind records.")},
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
]
