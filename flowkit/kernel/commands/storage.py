"""Commands about notes: their files, map entries, links and problems."""

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, Iterator

from ..context.document import one_line
from ..context.providers import Opened, Scope, Section
from ..errors import KernelError
from ..hooks.arrivals import notice_arrivals, settle_arrivals
from ..hooks.effects import repeats
from ..hooks.following import Following
from ..hooks.log import HookLog
from ..hooks.outside import file_status, first_look, outside_edits, refuse_outside
from ..hooks.signals import signal
from ..hooks.texts import effect_line, effect_text, failure_texts
from ..io.files import project_lock
from ..io.paths import contains, join, relative_path
from ..project.tree import Instance
from ..sessions.homes import settle_home, update_homes
from ..sessions.outside import OutsideEdits
from ..storage.api import Folder, Ref, Registered, StorageService, known_type, parse_ref
from .base import Command, arguments, flag, text
from .folders import describe_skipped, files_below, split_folders
from .limits import DEFAULT_LIMIT, cut_groups, cut_inside, page, paging, summary
from .project import describe_instances
from .secrets import secret_problems

if TYPE_CHECKING:
    from ..api import Kernel

ATTENTION_ORDER = 300
_MAX_EFFECTS = 10
# Entries of each kind when one instance is looked at, and when all are.
_ONE_LIMIT = 20
_ALL_LIMIT = 5
# What a registration may give an agent to do.
_ATTENTION = ("unlinked_prose", "broken_prose", "stale_prose", "dependents")


def setup(kernel: Kernel) -> None:
    """Join the entries with the outcome of a check, and let the marks of outside edits follow their notes."""
    kernel.providers.register("storage", _attention, order=ATTENTION_ORDER)
    kernel.open_observers.append(_look)
    kernel.map_observers.append(update_homes)
    kernel.rename_observers.append(lambda project, names: OutsideEdits(kernel.database, None).rename(project, names))
    kernel.folder_observers.append(lambda old, new: OutsideEdits(kernel.database, None).move_folder(old, new))


def open_storage(kernel: Kernel) -> StorageService:
    """Give access to the notes of an approved project as they are on disk now."""
    kernel.require_approved()
    return kernel.open_storage()


@contextmanager
def changing(kernel: Kernel, result: dict[str, Any]) -> Iterator[StorageService]:
    """Hold the project lock while maps are read and written, then tell the observers."""
    kernel.require_approved()
    with project_lock(kernel.root):
        storage = open_storage(kernel)
        yield storage
    effects = storage.publish()
    if effects:
        result["effects"] = effects


def _marks(kernel: Kernel, session: str | None, storage: StorageService, instance: Instance) -> OutsideEdits:
    """Return what a session knows about edits, after what is kept for the instance followed a moved folder."""
    storage.maps.all()  # Through the cache, which is much faster than reading a big one again.
    settle_home(kernel, instance, storage.maps.of(instance))
    return OutsideEdits(kernel.database, session)


def _look(kernel: Kernel, session: str, opened: Opened) -> None:
    """Look at the instance of an assignment, whose executor gets no entries and so no check."""
    instance = opened.skill.owner.instance if opened.skill is not None else None
    if instance is None or OutsideEdits(kernel.database, session).looked(instance.path):
        return
    with project_lock(kernel.root):
        storage = open_storage(kernel)
        try:
            first_look(storage, _marks(kernel, session, storage, instance), instance)
        except KernelError:
            pass  # A damaged map stops the commands on notes, not the skill.


def _only(args: dict[str, Any], *names: str) -> dict[str, Any]:
    return {name: args[name] for name in names if name in args}


def _failed(exc: KernelError) -> dict[str, str]:
    return {"code": exc.code, "message": exc.message}


def _check(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    checked: list[dict[str, Any]] = []
    result: dict[str, Any] = {"instances": checked}
    default = _ONE_LIMIT if "instance" in args else _ALL_LIMIT
    with changing(kernel, result) as storage:
        if "instance" in args:
            one = storage.project.instance(args["instance"])
            checked.append(_check_one(kernel, session, storage, one, args, default))
        else:
            for instance in storage.project.instances.values():
                try:
                    checked.append(_check_one(kernel, session, storage, instance, args, default))
                except KernelError as exc:
                    checked.append({"instance": instance.address, "problem": _failed(exc)})
        # A file that is gone or new may be a note that moved, and a note that moved may have references there.
        if any(item.keys() & {"crossed", "missing", "new"} for item in checked):
            result.update(storage.not_checked())
    return {**result, **_shown_effects(result, args, _ONE_LIMIT)}


def _shown_effects(result: dict[str, Any], args: dict[str, Any], default: int) -> dict[str, Any]:
    """Shorten the effects of change rules. What an operation gave comes only once, and so does a failure, so
    both are always there."""
    effects = result.get("effects", [])
    repeated = [effect for effect in effects if effect.get("action", "operation") != "operation"]
    kept = page(repeated, args, default)
    if len(kept) == len(repeated):
        return {}
    return {"effects": [effect for effect in effects if effect.get("action", "operation") == "operation"] + kept,
            "effects_not_shown": len(repeated) - len(kept)}


def _check_one(kernel: Kernel, session: str | None, storage: StorageService, instance: Instance,
               args: dict[str, Any], default: int) -> dict[str, Any]:
    marks = _marks(kernel, session, storage, instance)
    crossed = storage.follow(instance)
    found, moves = storage.check(instance)
    files = storage.maps.of(instance).files
    outside = outside_edits(storage, marks, instance, found.changed, found.missing)
    lists = {
        "changed": [{"path": path, "id": files[path].id, **({"outside": True} if path in outside else {})}
                    for path in found.changed],
        "missing": [{"path": path, "id": files[path].id} for path in found.missing],
        "moved": [cut_inside(item) for item in storage.describe_moves(moves)],
        "new": list(found.new),
        "crossed": crossed,
        "claimed_twice": storage.claims(instance.address),
    }
    return {"instance": instance.address, "unchanged": len(found.unchanged),
            **({"other_unregistered": found.other} if found.other else {}),
            **cut_groups(lists, args, default)}


def _attention(kernel: Kernel, session: str, scope: Scope) -> Iterator[Section]:
    """Check what is being entered and count the files that need attention."""
    if scope.kind == "skill" or (scope.kind == "project" and not scope.requested):
        return
    entered = scope.project.instances if scope.instance is None else [scope.instance.address]
    lines, crossed = [], []
    found_by_hooks: dict[str, Any] = {}
    with changing(kernel, found_by_hooks) as storage:
        for address in entered:
            try:
                instance = storage.project.instance(address)
                marks = _marks(kernel, session, storage, instance)
                crossed += storage.follow(instance)
                found, _ = storage.check(instance)
                outside = outside_edits(storage, marks, instance, found.changed, found.missing)
            except KernelError as exc:
                lines.append(f"- `{address}` — cannot be checked: {one_line(exc.message)}")
                continue
            own = [path for path in found.changed if path not in outside]
            counts = {"changed outside this session": outside, "changed": own, "missing": found.missing,
                      "new": found.new}
            listed = ", ".join(f"{len(paths)} {status}" for status, paths in counts.items() if paths)
            if listed:
                lines.append(f"- `{address}` — {listed}")
        for item in storage.not_checked().get("not_checked", ()) if crossed else ():
            lines.append(f"- `{item['instance']}` — its works may still use the former names of notes that moved to "
                         f"another instance: {one_line(item['problem']['message'])}")
    lines += [f"- {text}" for text in failure_texts(found_by_hooks.get("effects", []))]
    if lines:
        yield Section("files", "## Files that need attention\n\n`check <instance>` names them. Register your own "
                      "edits and new files; ask the owner about changes from outside and missing files.\n\n"
                      + "\n".join(lines))
    log, folders = HookLog(kernel.database), {scope.project.instances[item].path: item for item in entered}
    effects = []
    for effect in found_by_hooks.get("effects", []):
        if "action" in effect and repeats(effect):
            effects.append(effect)
        elif "action" in effect:
            log.keep(scope.project.instances[effect["instance"]].path, effect)
    # A size limit may leave the section out and an answer may get lost, so a result stays until it is confirmed.
    kept = log.kept(folders)
    if kept or effects:
        yield Section("hooks", _hook_results([*kept.values(), *effects], scope.instance is not None),
                      results=tuple(kept))


def _hook_results(effects: list[dict[str, Any]], complete: bool) -> str:
    """Show what the change rules of edited files gave; the entry of an instance shows it completely."""
    # An operation runs once for a text, so nobody could look its result up later.
    ran = [effect for effect in effects if effect["action"] == "operation"]
    shown = [*ran, *[effect for effect in effects if effect["action"] != "operation"][:_MAX_EFFECTS]]
    more = [f"{len(effects) - len(shown)} more; `check <instance>` shows all."] if len(effects) > len(shown) else []
    if complete:
        return "\n\n".join(["## Changes with a rule", *map(effect_text, shown), *more])
    return "## Changes with a rule\n\n" + "\n".join([*map(effect_line, shown), *(f"- {line}" for line in more)])


def _register(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    values = _only(args, "id", "type", "about")
    if len(args["paths"]) > 1 and ("moved_from" in args or values.keys() - {"type"}):
        raise KernelError("invalid_request", "Give id, about and moved_from to one file at a time.")
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        instance = storage.project.instance(args["instance"])
        named, folders = split_folders(storage, instance, args["paths"], args.keys())
        if folders and "type" in values:
            known_type(storage.project, instance, values["type"])
        moved_from, marks = args.get("moved_from"), _marks(kernel, session, storage, instance)
        # Before anything is handed over, because that would register half of what is refused.
        refuse_outside(storage, marks, instance, named,
                       storage.origin(instance, named[0], args.get("id"), moved_from) if len(named) == 1 else None)
        unavailable: tuple[str, ...] = ()
        if folders:
            found = files_below(storage, marks, instance, folders, named)
            for path in named:
                if path in found.unavailable:
                    raise found.unavailable[path]
            result.update(found.described(storage, instance))
            done, crossed, skipped = storage.register_folder_files(instance, named, found.new, found.edited,
                                                                  values, found.digests)
            result.update(describe_skipped({**found.skipped, **skipped}))
            unavailable = tuple(join(instance.path, path) for path in (*found.unavailable, *skipped))
        else:
            force = args.get("force", False)
            crossed = storage.arrivals(instance, named, moved_from, values, force=force)
            done = storage.register(instance, named, values, force=force, moved_from=None if crossed else moved_from)
        if crossed:
            result["crossed"] = crossed
        if crossed or any(_renamed(item) for item in done):
            result.update(storage.not_checked())
        elif any(item.change is not None and item.change.previous is None for item in done):
            # A new note may be one of a map that cannot be read.
            result.update(storage.not_checked(links_only=True))
        marks.own(instance.path, [item.entry.id for item in done if item.change is not None])
        result.update(summary(storage.describe_registered(done, unavailable=unavailable), _ATTENTION, args, _ONE_LIMIT))
    return {**result, **_shown_effects(result, args, _ONE_LIMIT)}


def _renamed(item: Registered) -> bool:
    previous = item.change.previous if item.change is not None else None
    return previous is not None and previous.id != item.entry.id


def _accept(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"instance": args["instance"]}
    notes, moved_from = args["notes"], args.get("moved_from")
    if len(notes) > 1 and moved_from is not None:
        raise KernelError("invalid_request", "Give moved_from to one file at a time.")
    with changing(kernel, result) as storage:
        instance = storage.project.instance(args["instance"])
        marks = _marks(kernel, session, storage, instance)
        if moved_from is not None:
            path = storage.note_path(instance, notes[0])
            if storage.origin(instance, path, None, moved_from) is None:
                raise KernelError("unknown_note", f"{moved_from} is no note whose file is gone, so {path} cannot be "
                                  "accepted for it.", note=moved_from, path=path)
            crossed = storage.arrivals(instance, [path], moved_from, accept=True)
            if crossed:
                result["crossed"], moved_from = crossed, None
                result.update(storage.not_checked())
        done = storage.register(instance, notes, {}, accept=True, moved_from=moved_from)
        marks.own(instance.path, [item.entry.id for item in done])
        result.update(summary(storage.describe_registered(done), _ATTENTION, args, _ONE_LIMIT))
    return {**result, **_shown_effects(result, args, _ONE_LIMIT)}


def _revert(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        instance = storage.project.instance(args["instance"])
        done = storage.revert(instance, args["notes"])
        files = storage.maps.of(instance).files
        _marks(kernel, session, storage, instance).settle(instance.path, [files[path].id for path, _ in done])
        result.update(summary(({"path": path, "status": "reverted" if written else "unchanged"}
                               for path, written in done), (), args, _ONE_LIMIT))
    return result


def _note_status(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    return file_status(open_storage(kernel), OutsideEdits(kernel.database, session), args["path"],
                       before_edit=args.get("before_edit", False))


def _describe(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    values = _only(args, "id", "type", "about", "on_change")
    if not values:
        raise KernelError("invalid_request", "Give at least one of id, type, about and on_change.")
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        instance = storage.project.instance(args["instance"])
        if "on_change" in values:
            notice_arrivals(kernel, storage, instance)
        path, entry = storage.describe(instance, args["note"], values)
        if "on_change" in values and isinstance(entry, Folder):
            settle_arrivals(kernel, storage, instance, path)
        result.update({"folder": path, **entry.as_dict()} if isinstance(entry, Folder)
                      else {"path": path, **entry.shown()})
        if "id" in values:
            result.update(storage.not_checked())
    if values.keys() & {"on_change", "type"}:
        # Whoever wrote these notes hears of them only while they have a rule.
        signal(kernel.root, (item.session for item in Following(kernel.database).of_instance(instance.path)))
    return result


def _forget(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        instance = storage.project.instance(args["instance"])
        done = storage.forget(instance, args["note"], force=args.get("force", False))
        if done.change is None:
            result.update(folder=done.path, forgotten=True)
        else:
            result.update(path=done.path, id=done.change.entry.id, forgotten=True,
                          file_exists=(instance.folder / done.path).is_file())
            if done.users:
                result.update(cut_inside({"still_used_by": list(done.users)}))
            result.update(storage.not_checked())
        if done.editions:
            result["deleted_editions"] = list(done.editions)
    return result


def _read(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    with changing(kernel, result) as storage:
        acting = storage.project.instance(args["instance"])
        ref = parse_ref(args["ref"])
        plain = storage.resolve(acting, Ref(ref.id, ref.address))
        owner = plain.instance
        path, status = storage.note_status(owner, ref.id)
        target = storage.resolve(acting, ref)
        result.update(ref=str(ref.seen_from(acting.address)), instance=owner.address, path=path, status=status,
                      **target.entry.shown())
        if ref.edition:
            result.update(edition=ref.edition, current_edition=target.entry.edition)
        if target.archived is not None:
            result.update(archived=True, file=str(target.archived))
        elif ref.edition and status in ("changed", "missing"):
            result.update(copy=True, file=str(storage.copy_file(owner, ref.id)))
        elif status != "missing":
            result["file"] = str(owner.folder / path)
    return result


def _map(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    storage = open_storage(kernel)
    instance = storage.project.instance(args["instance"])
    content = storage.maps.of(instance)
    prefix = relative_path(args.get("folder", "."), "folder")
    entries = {path: entry for path, entry in content.below(prefix).items() if args.get("type") in (None, entry.type)}
    folders = [{"path": path, **folder.as_dict(), "files": len(content.below(path))}
               for path, folder in content.folders.items() if contains(prefix, path)]
    shown = page(list(entries.items()), args)
    files = [{"path": path, **{key: value for key, value in entry.shown().items() if key != "links"}}
             for path, entry in shown]
    more = {"total": len(entries)} if len(entries) > len(shown) else {}
    return {"instance": instance.address, "folder": join(instance.path, prefix), "folders": folders, "files": files,
            **more}


def _ignore(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        instance = storage.project.instance(args["instance"])
        patterns, kept = storage.ignore(instance, args.get("add", ()), args.get("remove", ()))
        result.update(ignore=patterns, **cut_inside({"still_registered": kept} if kept else {}))
    return result


def _types(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    storage = open_storage(kernel)
    instance = storage.project.instance(args["instance"])
    relations = [{"name": item.name, "defined_by": item.owner, "description": item.description,
                  **({"from": list(item.sources)} if item.sources is not None else {}),
                  **({"to": list(item.targets)} if item.targets is not None else {})}
                 for item in storage.relations_of(instance)]
    return {"instance": instance.address, "types": storage.types_of(instance), "relations": relations}


def _link(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        done = storage.link(storage.project.instance(args["instance"]), args["note"], args["relation"],
                            args["targets"])
        result.update(note=done.entry.id, path=done.path, added=list(done.refs),
                      links=done.entry.as_dict().get("links", {}))
        if done.editions:
            result["archived_editions"] = list(done.editions)
    return result


def _unlink(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        done = storage.unlink(storage.project.instance(args["instance"]), args["note"], args["relation"],
                              args["targets"])
        result.update(note=done.entry.id, path=done.path, removed=list(done.refs),
                      links=done.entry.as_dict().get("links", {}))
        if done.editions:
            result["deleted_editions"] = list(done.editions)
    return result


def _links(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    storage = open_storage(kernel)
    acting = storage.project.instance(args["instance"])
    found = storage.links_of(acting, parse_ref(args["ref"]))
    shown = cut_groups({key: found[key] for key in ("outgoing", "incoming")}, args, DEFAULT_LIMIT)
    return {"instance": acting.address, "note": found["note"], "outgoing": [], "incoming": [], **shown,
            **storage.not_checked(links_only=True)}


def _relink(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    with changing(kernel, result) as storage:
        result.update(cut_inside(storage.relink(args["old"], args["new"])))
    return result


def _problems(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    if args.get("all") and "instance" in args:
        raise KernelError("invalid_request", "Name one instance or ask for all of them.")
    storage = open_storage(kernel)
    project = storage.project
    if "instance" in args:
        instance = project.instance(args["instance"])
        listed = storage.problems([instance])[instance.address]
        if isinstance(listed, KernelError):
            raise listed
        return {"instances": [{"instance": instance.address, **_shown_problems(
            {**listed, **_beyond_notes(kernel, storage, instance)}, args, _ONE_LIMIT)}], **storage.not_checked()}
    found = []
    for address, listed in storage.problems(project.instances.values()).items():
        shown = ({"problem": _failed(listed)} if isinstance(listed, KernelError) else _shown_problems(
            {**listed, **_beyond_notes(kernel, storage, project.instances[address])}, args, _ALL_LIMIT))
        if shown:
            found.append({"instance": address, **shown})
    broken = describe_instances(storage)["broken"]
    return {"instances": found, **({"broken": broken} if broken else {}),
            **storage.not_checked(reported_broken=True)}


def _beyond_notes(kernel: Kernel, storage: StorageService, instance: Instance) -> dict[str, list[dict[str, Any]]]:
    """List the problems of an instance that its notes do not show, by kind."""
    return {**kernel.open_state(storage).disorder(instance), "secrets": secret_problems(kernel, instance)}


def _shown_problems(found: dict[str, Any], args: dict[str, Any], default: int) -> dict[str, Any]:
    lists = {kind: items for kind, items in found.items() if isinstance(items, list)}
    return {**{kind: value for kind, value in found.items() if kind not in lists}, **cut_groups(lists, args, default)}


def _texts(description: str) -> dict[str, Any]:
    return {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": r"\S"}, "description": description}


_INSTANCE = text("Address of the instance you work in.")
_NOTE = text("Path in the instance, or id.")
_NOTES = _texts("Paths in the instance, or ids.")
_REF = text("Note reference: [address:]id[@edition].")
_ID = text("Short permanent name, unique in the instance.")
_TYPE = text("Note type; see types.")
_ABOUT = {"type": "string", "description": "What it is about, in one line. Empty text removes it from a note."}
_RELATION = text("Relation; see types.")
_TARGETS = _texts("Note references: [address:]id[@edition]. With an edition the link is pinned to it.")

_PAGE = paging(_ONE_LIMIT, "entries of each kind")

COMMANDS: tuple[Command, ...] = (
    Command("check", "Compare files with the map and follow moved files. Without an instance check all of them.",
            arguments({"instance": _INSTANCE, **_PAGE}), _check, positional=("instance",)),
    Command("register", "Register your new or edited files, or all in a folder, in the map.",
            arguments({"instance": _INSTANCE,
                       "paths": _texts("Files or folders, relative to the instance folder. A folder takes eligible "
                                       "files and reports individual refusals; . is the whole instance."),
                       "id": _ID, "type": _TYPE, "about": _ABOUT,
                       "moved_from": text("Former path of the file, when it was moved and edited; <address>:<id> when "
                                          "it came from another instance."),
                       "force": flag("Register files that the ignore globs of the map or git leave out.")},
                      ["instance", "paths"]),
            _register, positional=("instance", "paths")),
    Command("accept", "Register edits made outside the session, after the owner agreed.",
            arguments({"instance": _INSTANCE, "notes": _NOTES,
                       "moved_from": text("Former path of the one file given, or its name <address>:<id> in another "
                                          "instance, when the note was moved after the edit.")},
                      ["instance", "notes"]), _accept,
            positional=("instance", "notes")),
    Command("revert", "Restore the registered text of edited or missing files, after the owner agreed.",
            arguments({"instance": _INSTANCE, "notes": _NOTES}, ["instance", "notes"]), _revert,
            positional=("instance", "notes")),
    Command("note-status", "For wrappers: tell what one file is to the project, before or after an agent edits it.",
            arguments({"path": text("The file, absolute or relative to the project."),
                       "before_edit": flag("The file is about to be edited; an edit found now is somebody else's.")},
                      ["path"]), _note_status, "tool", positional=("path",)),
    Command("describe", "Change what the map says about a note or a folder.",
            arguments({"instance": _INSTANCE, "note": text("Path of a note or folder in the instance, or a note id."),
                       "id": _ID, "type": _TYPE, "about": _ABOUT, "on_change": {"description":
                       "What to do when it changes: notify, {hint: text}, {operation: name}, or null for nothing."}},
                      ["instance", "note"]), _describe, positional=("instance", "note")),
    Command("forget", "Remove a note or a folder description from the map. The file itself stays.",
            arguments({"instance": _INSTANCE, "note": text("Path of a note or folder in the instance, or a note id."),
                       "force": flag("Do it although other notes or works refer to the note.")},
                      ["instance", "note"]), _forget, positional=("instance", "note")),
    Command("read", "Find the file of a note and tell whether it changed since it was registered.",
            arguments({"instance": _INSTANCE, "ref": _REF}, ["instance", "ref"]), _read,
            positional=("instance", "ref")),
    Command("map", "List the folders and notes of an instance.",
            arguments({"instance": _INSTANCE, "folder": text("Only this folder of the instance."), "type": _TYPE,
                       **paging(of="files")},
                      ["instance"]), _map, positional=("instance", "folder")),
    Command("ignore", "Show or change the globs of files that the map leaves out, such as build/** or *.log.",
            arguments({"instance": _INSTANCE,
                       "add": _texts("Globs to add, relative to the instance folder. * stays in one folder, ** crosses "
                                     "folders, and a glob without / matches in every folder."),
                       "remove": _texts("Globs to remove, as they are listed.")}, ["instance"]), _ignore,
            positional=("instance",)),
    Command("types", "List the note types and relations available in an instance.",
            arguments({"instance": _INSTANCE}, ["instance"]), _types, positional=("instance",)),
    Command("link", "Link a note of your instance to other notes of the project.",
            arguments({"instance": _INSTANCE, "note": _NOTE, "relation": _RELATION, "targets": _TARGETS},
                      ["instance", "note", "relation", "targets"]), _link,
            positional=("instance", "note", "relation", "targets")),
    Command("unlink", "Remove links of a note of your instance.",
            arguments({"instance": _INSTANCE, "note": _NOTE, "relation": _RELATION, "targets": _TARGETS},
                      ["instance", "note", "relation", "targets"]), _unlink,
            positional=("instance", "note", "relation", "targets")),
    Command("links", "Show what a note links to and what links to it.",
            arguments({"instance": _INSTANCE, "ref": _REF, **paging(of="links in each direction")},
                      ["instance", "ref"]), _links,
            positional=("instance", "ref")),
    Command("relink", "Correct every stored reference in the project after the address of an instance changed. "
            "connect, disconnect and problems tell when this is needed.",
            arguments({"old": text("Address that the references still use."),
                       "new": text("Address the same instance has now.")}, ["old", "new"]), _relink,
            positional=("old", "new")),
    Command("problems", "List lost links and files, missing descriptions and secrets, and broken instances.",
            arguments({"instance": _INSTANCE, "all": flag("Look at every instance; the default without an instance."),
                       **_PAGE}),
            _problems, positional=("instance",)),
)
