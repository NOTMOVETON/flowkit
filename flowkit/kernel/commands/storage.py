"""Commands about notes: their files, map entries, links and problems."""

from __future__ import annotations

from contextlib import contextmanager
from functools import partial
from typing import TYPE_CHECKING, Any, Iterator

from ..context.document import one_line
from ..context.providers import Scope, Section
from ..errors import KernelError
from ..hooks.effects import repeats
from ..hooks.log import HookLog
from ..hooks.texts import effect_line, effect_text
from ..io.files import project_lock
from ..io.paths import contains, join, relative_path
from ..project.tree import Instance
from ..storage import links as note_links
from ..storage import register as registration
from ..storage import report
from ..storage.definitions import relations_of, types_of
from ..storage.describe import describe, forget
from ..storage.map import Folder
from ..storage.problems import problems
from ..storage.prose_index import ProseIndex
from ..storage.refs import Ref, parse_ref
from ..storage.relink import relink
from ..storage.scan import Ignore, ignore_pattern
from ..storage.service import Storage
from .base import Command, arguments, flag, text
from .project import describe_instances

if TYPE_CHECKING:
    from ..api import Kernel

ATTENTION_ORDER = 300
_DEFAULT_LIMIT = 100
_MAX_LIMIT = 1000
_MAX_EFFECTS = 10


def setup(kernel: Kernel) -> None:
    """Join the entries with the outcome of a check."""
    kernel.providers.register("storage", _attention, order=ATTENTION_ORDER)


def open_storage(kernel: Kernel) -> Storage:
    """Give access to the notes of the project as they are on disk now.

    Other areas join in through two lists of the kernel, filled from their ``setup``: ``change_observers`` and
    ``reference_sources``, see :class:`~flowkit.kernel.storage.service.Storage`.
    """
    kernel.require_approved()
    return Storage(kernel.project(), observers=kernel.change_observers,
                   reference_sources=kernel.reference_sources)


@contextmanager
def changing(kernel: Kernel, result: dict[str, Any]) -> Iterator[Storage]:
    """Hold the project lock while maps are read and written, then tell the observers."""
    kernel.require_approved()
    with project_lock(kernel.root):
        storage = open_storage(kernel)
        yield storage
    effects = storage.publish()
    if effects:
        result["effects"] = effects


def _only(args: dict[str, Any], *names: str) -> dict[str, Any]:
    return {name: args[name] for name in names if name in args}


def _failed(exc: KernelError) -> dict[str, str]:
    return {"code": exc.code, "message": exc.message}


def _check(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    checked: list[dict[str, Any]] = []
    result: dict[str, Any] = {"instances": checked}
    with changing(kernel, result) as storage:
        if "instance" in args:
            checked.append(_check_one(storage, storage.project.instance(args["instance"])))
            return result
        for instance in storage.project.instances.values():
            try:
                checked.append(_check_one(storage, instance))
            except KernelError as exc:
                checked.append({"instance": instance.address, "problem": _failed(exc)})
    return result


def _check_one(storage: Storage, instance: Instance) -> dict[str, Any]:
    found, moves = registration.check(storage, instance)
    files = storage.maps.of(instance).files
    lists = {
        "changed": [{"path": path, "id": files[path].id} for path in found.changed],
        "missing": [{"path": path, "id": files[path].id} for path in found.missing],
        "moved": report.moves(storage, moves),
        "new": list(found.new),
    }
    return {"instance": instance.address, "unchanged": len(found.unchanged),
            **{status: items for status, items in lists.items() if items}}


def _attention(kernel: Kernel, session: str, scope: Scope) -> Iterator[Section]:
    """Check what is being entered and count the files that need attention."""
    if scope.kind == "skill" or (scope.kind == "project" and not scope.requested):
        return
    entered = scope.project.instances if scope.instance is None else [scope.instance.address]
    lines = []
    found_by_hooks: dict[str, Any] = {}
    with changing(kernel, found_by_hooks) as storage:
        for address in entered:
            try:
                found, _ = registration.check(storage, storage.project.instance(address))
            except KernelError as exc:
                lines.append(f"- `{address}` — cannot be checked: {one_line(exc.message)}")
                continue
            counts = {"changed": found.changed, "missing": found.missing, "new": found.new}
            listed = ", ".join(f"{len(paths)} {status}" for status, paths in counts.items() if paths)
            if listed:
                lines.append(f"- `{address}` — {listed}")
    if lines:
        yield Section("files", "## Files that need attention\n\n`check <instance>` names them. Register your own "
                      "edits and new files; ask the owner about other changes and missing files.\n\n"
                      + "\n".join(lines))
    log, folders = HookLog(kernel.database), {scope.project.instances[item].path: item for item in entered}
    effects = []
    for effect in found_by_hooks.get("effects", []):
        if "action" in effect and repeats(effect):
            effects.append(effect)
        elif "action" in effect:
            log.keep(scope.project.instances[effect["instance"]].path, effect)
    # A size limit may leave the section out, so a result stays until an answer has really shown it.
    kept = log.kept(folders)
    if kept or effects:
        yield Section("hooks", _hook_results([*kept.values(), *effects], scope.instance is not None),
                      partial(log.shown, list(kept)))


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
        done = registration.register(storage, instance, args["paths"], values, force=args.get("force", False),
                                     moved_from=args.get("moved_from"))
        result["notes"] = report.registrations(storage, done)
    return result


def _accept(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        instance = storage.project.instance(args["instance"])
        done = registration.register(storage, instance, args["notes"], {}, accept=True)
        result["notes"] = report.registrations(storage, done)
    return result


def _revert(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        done = registration.revert(storage, storage.project.instance(args["instance"]), args["notes"])
        result["notes"] = [{"path": path, "status": "reverted" if written else "unchanged"} for path, written in done]
    return result


def _describe(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    values = _only(args, "id", "type", "about", "on_change")
    if not values:
        raise KernelError("invalid_request", "Give at least one of id, type, about and on_change.")
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        path, entry = describe(storage, storage.project.instance(args["instance"]), args["note"], values)
        result.update({"folder": path, **entry.as_dict()} if isinstance(entry, Folder)
                      else {"path": path, **report.entry_view(entry)})
    return result


def _forget(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        instance = storage.project.instance(args["instance"])
        done = forget(storage, instance, args["note"])
        if done.change is None:
            result.update(folder=done.path, forgotten=True)
        else:
            result.update(path=done.path, id=done.change.entry.id, forgotten=True,
                          file_exists=(instance.folder / done.path).is_file())
            if done.change.dependents:
                result["dependents"] = [item.seen_from(instance.address) for item in done.change.dependents]
        if done.editions:
            result["deleted_editions"] = list(done.editions)
    return result


def _read(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    with changing(kernel, result) as storage:
        acting = storage.project.instance(args["instance"])
        ref = parse_ref(args["ref"])
        plain = note_links.resolve(storage, acting, Ref(ref.id, ref.address))
        owner = plain.instance
        path, status = registration.note_status(storage, owner, ref.id)
        target = note_links.resolve(storage, acting, ref)
        result.update(ref=str(ref.seen_from(acting.address)), instance=owner.address, path=path, status=status,
                      **report.entry_view(target.entry))
        if ref.edition:
            result.update(edition=ref.edition, current_edition=target.entry.edition)
        if target.archived is not None:
            result.update(archived=True, file=str(target.archived))
        elif ref.edition and status in ("changed", "missing"):
            result.update(copy=True, file=str(storage.shadows.file(owner.address, ref.id)))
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
    shown = list(entries.items())[:args.get("limit", _DEFAULT_LIMIT)]
    files = [{"path": path, **{key: value for key, value in report.entry_view(entry).items() if key != "links"}}
             for path, entry in shown]
    more = {"not_shown": len(entries) - len(shown)} if len(entries) > len(shown) else {}
    return {"instance": instance.address, "folder": join(instance.path, prefix), "folders": folders, "files": files,
            **more}


def _ignore(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        instance = storage.project.instance(args["instance"])
        content = storage.maps.of(instance)
        added = [ignore_pattern(item) for item in args.get("add", ())]
        patterns = [item for item in dict.fromkeys((*content.ignore, *added)) if item not in args.get("remove", ())]
        if patterns != list(content.ignore):
            storage.maps.save(instance, content.with_ignore(patterns))
        rules = Ignore(patterns)
        kept = [path for path in sorted(content.files) if rules.file(path)]
        result.update(ignore=patterns, **({"still_registered": kept} if kept else {}))
    return result


def _types(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    project = kernel.project()
    instance = project.instance(args["instance"])
    relations = [{"name": item.name, "defined_by": item.owner, "description": item.description,
                  **({"from": list(item.sources)} if item.sources is not None else {}),
                  **({"to": list(item.targets)} if item.targets is not None else {})}
                 for item in relations_of(project, instance)]
    return {"instance": instance.address, "types": types_of(project, instance), "relations": relations}


def _link(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        done = note_links.link(storage, storage.project.instance(args["instance"]), args["note"], args["relation"],
                               args["targets"])
        result.update(note=done.entry.id, path=done.path, added=list(done.refs),
                      links=done.entry.as_dict().get("links", {}))
        if done.editions:
            result["archived_editions"] = list(done.editions)
    return result


def _unlink(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"instance": args["instance"]}
    with changing(kernel, result) as storage:
        done = note_links.unlink(storage, storage.project.instance(args["instance"]), args["note"], args["relation"],
                                 args["targets"])
        result.update(note=done.entry.id, path=done.path, removed=list(done.refs),
                      links=done.entry.as_dict().get("links", {}))
        if done.editions:
            result["deleted_editions"] = list(done.editions)
    return result


def _links(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    storage = open_storage(kernel)
    acting = storage.project.instance(args["instance"])
    return {"instance": acting.address, **note_links.links_of(storage, acting, parse_ref(args["ref"]))}


def _relink(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    with changing(kernel, result) as storage:
        result.update(relink(storage, args["old"], args["new"], kernel.reference_rewriters))
    return result


def _problems(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    if args.get("all") and "instance" in args:
        raise KernelError("invalid_request", "Name one instance or ask for all of them.")
    storage = open_storage(kernel)
    project = storage.project
    index = ProseIndex(storage)
    if "instance" in args:
        instance = project.instance(args["instance"])
        return {"instances": [{"instance": instance.address, **problems(storage, instance, index)}]}
    found = []
    for instance in project.instances.values():
        try:
            listed: dict[str, Any] = problems(storage, instance, index)
        except KernelError as exc:
            listed = {"problem": _failed(exc)}
        if listed:
            found.append({"instance": instance.address, **listed})
    broken = describe_instances(project)["broken"]
    return {"instances": found, **({"broken": broken} if broken else {})}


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

COMMANDS: list[Command] = [
    Command("check", "Compare files with the map and follow moved files. Without an instance check all of them.",
            arguments({"instance": _INSTANCE}), _check, positional=("instance",)),
    Command("register", "Register your new or edited files in the map.",
            arguments({"instance": _INSTANCE, "paths": _texts("Files, relative to the instance folder."), "id": _ID,
                       "type": _TYPE, "about": _ABOUT,
                       "moved_from": text("Former path of the file in the instance, when it was moved and edited."),
                       "force": flag("Register files that the ignore globs of the map leave out.")},
                      ["instance", "paths"]),
            _register, positional=("instance", "paths")),
    Command("accept", "Register edits made outside the session, after the owner agreed.",
            arguments({"instance": _INSTANCE, "notes": _NOTES}, ["instance", "notes"]), _accept,
            positional=("instance", "notes")),
    Command("revert", "Restore the registered text of edited or missing files, after the owner agreed.",
            arguments({"instance": _INSTANCE, "notes": _NOTES}, ["instance", "notes"]), _revert,
            positional=("instance", "notes")),
    Command("describe", "Change what the map says about a note or a folder.",
            arguments({"instance": _INSTANCE, "note": text("Path of a note or folder in the instance, or a note id."),
                       "id": _ID, "type": _TYPE, "about": _ABOUT, "on_change": {"description":
                       "What to do when it changes: notify, {hint: text}, {operation: name}, or null for nothing."}},
                      ["instance", "note"]), _describe, positional=("instance", "note")),
    Command("forget", "Remove a note or a folder description from the map. The file itself stays.",
            arguments({"instance": _INSTANCE, "note": text("Path of a note or folder in the instance, or a note id.")},
                      ["instance", "note"]), _forget, positional=("instance", "note")),
    Command("read", "Find the file of a note and tell whether it changed since it was registered.",
            arguments({"instance": _INSTANCE, "ref": _REF}, ["instance", "ref"]), _read,
            positional=("instance", "ref")),
    Command("map", "List the folders and notes of an instance.",
            arguments({"instance": _INSTANCE, "folder": text("Only this folder of the instance."), "type": _TYPE,
                       "limit": {"type": "integer", "minimum": 1, "maximum": _MAX_LIMIT,
                                 "description": f"At most this many files; {_DEFAULT_LIMIT} by default."}},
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
            arguments({"instance": _INSTANCE, "ref": _REF}, ["instance", "ref"]), _links,
            positional=("instance", "ref")),
    Command("relink", "Correct every stored reference in the project after the address of an instance changed. "
            "connect, disconnect and problems tell when this is needed.",
            arguments({"old": text("Address that the references still use."),
                       "new": text("Address the same instance has now.")}, ["old", "new"]), _relink,
            positional=("old", "new")),
    Command("problems", "List lost links and files, missing descriptions and broken instances.",
            arguments({"instance": _INSTANCE, "all": flag("Look at every instance; the default without an instance.")}),
            _problems, positional=("instance",)),
]
