"""Commands about the project as a whole and what a person allows it to do."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Any, Collection, Iterable, Literal, Sequence

from ..context.maps import description_of
from ..errors import KernelError
from ..extensions.approvals import approval_command
from ..extensions.origin import source_description
from ..extensions.sources import BUNDLED, refuse_private_source, without_password
from ..extensions.store import fetch_and_install
from ..io.files import project_lock, write_text
from ..io.git import ignore_folder, near_repository
from ..io.paths import PROJECT_FILE, join, real_path
from ..project.config import ExtensionPin, load_config, new_config
from ..project.locations import Locations
from ..project.mapfile import MAP_FILE
from ..project.pointer import AGENTS, CLAUDE, LINE, add_pointer, files_without_pointer, is_named
from ..project.tree import Project, load_pinned
from ..sessions.notices import Notices
from ..storage.api import StorageService
from .base import Command, arguments, flag, text
from .consent import ask
from .limits import cut_inside
from .search_models import model_hint, project_model_warning
from .secrets import secret_problems

if TYPE_CHECKING:
    from ..api import Kernel

_CACHE = ".flowkit"
GIT_HINT = (".gitattributes asks for the merge driver of FlowKit, but git does not know it on this machine, so maps "
            "and state would be merged line by line. Run: flowkit setup-git")


def describe_extensions(kernel: Kernel, *, with_sources: bool = False) -> list[dict[str, Any]]:
    """Describe project extensions and whether they work, optionally with their source and feedback contact."""
    result = []
    for pin in load_config(kernel.root).extensions.values():
        node: dict[str, Any] = {"id": pin.id, **_origin(pin)}
        try:
            extension = load_pinned(pin, kernel.root, kernel.store, kernel.approvals)
            node.update(version=extension.version, code_approved=kernel.approvals.code_approved(extension))
            if with_sources:
                details = source_description(kernel.store, kernel.sources, extension)
                node.update({key: value for key, value in details.items() if key not in node})
        except KernelError as exc:
            node["problem"] = {"code": exc.code, "message": exc.message}
        if not pin.portable:
            node["portable"] = False
        if pin.source and node.get("source") != pin.source:
            node["source_warning"] = f"Remove credentials or the query from the source in {PROJECT_FILE}."
        result.append(node)
    return result


def _not_portable(pins: Iterable[ExtensionPin]) -> str:
    """Say which extensions other machines cannot install from what the project records, or nothing."""
    found = [f"{pin.id} ({without_password(pin.path or pin.source or '')})" for pin in pins if not pin.portable]
    return (f"The project names a folder that exists only on one machine for {', '.join(found)}, so sync cannot "
            f"install it elsewhere. In {PROJECT_FILE} write the folder relative to the project, or a git+<url>."
            ) if found else ""


def _origin(pin: ExtensionPin) -> dict[str, Any]:
    if pin.path is not None:
        return {"working": True, "path": pin.path}
    return {"version": pin.version, **({"source": without_password(pin.source)} if pin.source else {})}


def _declared(node: dict[str, Any]) -> str:
    """Say in one line which files a project uses for an extension."""
    if node.get("working"):
        return f"{node['id']} from the folder {node['path']}, as it is at any time"
    return f"{node['id']}@{node['version']}" + (f" from {node['source']}" if "source" in node else "")


def describe_instances(storage: StorageService) -> dict[str, list[dict[str, Any]]]:
    """Describe working instances and, separately, the broken ones with the reason."""
    project, instances = storage.project, []
    for item in project.instances.values():
        node: dict[str, Any] = {"address": item.address, "path": item.path, "extension": item.extension.ref,
                "description": description_of(storage, item)}
        if item.extension.origin == "working":
            node["working"] = True
        if item.warnings:
            node["warnings"] = [{"code": warning.code, "message": warning.message} for warning in item.warnings]
        instances.append(node)
    broken = [{"address": item.address, "path": item.path, "extension": item.extension_id,
               "reason": {"code": item.error.code, "message": item.error.message}}
              for item in project.broken.values()]
    return {"instances": instances, "broken": broken}


def _damaged(kernel: Kernel, storage: StorageService) -> list[dict[str, str]]:
    """List the maps and state files that cannot be read. Their instances go on without them."""
    state, found = kernel.open_state(storage), []
    for item in storage.project.instances.values():
        if (error := storage.maps.errors.get(item.address)) is not None:
            file = join(item.path, MAP_FILE)
            found.append({"address": item.address, "code": error.code,
                          "message": error.message if file in error.message else f"{file}: {error.message}"})
        found += [{"address": item.address, "code": wrong["code"], "message": wrong["message"]}
                  for wrong in state.damaged(item)]
    return found


def _project_warnings(kernel: Kernel, project: Project) -> list[dict[str, str]]:
    """Say why the instructions of the project cannot be read, without which nothing can be opened."""
    source = project.config.instructions
    try:
        if source is not None:
            Locations(kernel.root, kernel.approvals).read(".", source, "instructions")
    except KernelError as exc:
        return [{"code": exc.code, "message": f"{exc.message.rstrip('.')}. As long as this is so, "
                                              "nothing of this project can be opened."}]
    return []


def _overview(kernel: Kernel, storage: StorageService) -> dict[str, Any]:
    project = storage.project
    description = {"description": project.config.description} if project.config.description else {}
    warnings = _project_warnings(kernel, project)
    return {**description, **({"warnings": warnings} if warnings else {}), "core": kernel.core.ref,
            **describe_instances(storage),
            "extensions": describe_extensions(kernel)}


def _status(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    if not kernel.approvals.project_allowed(kernel.root):
        return {"root": str(kernel.root), "approved": False,
                "hint": "A person must review this project and run: flowkit allow"}
    storage = kernel.open_storage()
    project = storage.project
    notices = sum(Notices(kernel.database).counts(project).values())
    secrets = [{"instance": item.address, **problem} for item in project.instances.values()
               for problem in secret_problems(kernel, item)]
    # Wrappers can ask without a session. Keep the one-time hint for someone who will see it.
    hint = model_hint(kernel) if session is not None else {}
    damaged = _damaged(kernel, storage) if session is not None else []
    overview = _overview(kernel, storage)
    if warning := project_model_warning(kernel, project.config.search.get("model")):
        overview.setdefault("warnings", []).append(warning)
    return {"root": str(kernel.root), "approved": True, **overview,
            **({"damaged": damaged} if damaged else {}),
            **(cut_inside({"secrets": secrets}) if secrets else {}), **_hints(kernel, storage), **hint,
            "counts": {"instances": len(project.instances), "broken": len(project.broken), "notices": notices}}


def _hints(kernel: Kernel, storage: StorageService) -> dict[str, str]:
    """Name what is not set up on this machine or in the repository, each with the way to do it."""
    hints = {}
    if kernel.open_state(storage).driver_missing():
        hints["git_hint"] = GIT_HINT
    if message := _not_portable(storage.project.config.extensions.values()):
        hints["source_hint"] = message
    if not is_named(kernel.root):
        hints["agents_hint"] = (f"Neither {AGENTS} nor {CLAUDE} names FlowKit, so agents without its plugin do not "
                                f"find it. Add this line to {AGENTS}: {LINE}")
    return hints


def _refuse_existing(root: Path) -> None:
    if os.path.lexists(root / PROJECT_FILE):
        raise KernelError("already_initialized", f"{PROJECT_FILE} already exists here. To approve it, run: "
                          "flowkit allow", root=str(root))


def _init(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    root, append = kernel.root, args.get("agents_file", False)
    _refuse_existing(root)
    repository = near_repository(root)
    ask(kernel, "Create a FlowKit project and let agents read its texts",
        {"project": root, "description": args.get("description"),
         "git": "FlowKit will merge its own files: .gitattributes and the local git configuration name its driver"
         if repository else None,
         "rules files": f"a line about FlowKit is added to {', '.join(files_without_pointer(root)) or 'none'}"
         if append else None})
    root.mkdir(parents=True, exist_ok=True)
    with project_lock(root):
        _refuse_existing(root)
        ignored = repository and ignore_folder(root, _CACHE)
        write_text(root, PROJECT_FILE, new_config(args.get("description")), exclusive=True)
        pointed = add_pointer(root) if append else []
    kernel.approvals.allow_project(root)
    result: dict[str, Any] = {"root": str(root), "approved": True, "gitignore_updated": ignored}
    if repository:
        try:
            done = kernel.open_state(kernel.open_storage()).setup_git()
            result["git"] = {"merge_driver": done["driver"], "attributes": done["attributes"]}
        except KernelError as exc:
            result["git_problem"] = exc.as_dict()
    if append:
        result["agents_files_updated"] = pointed
    elif lacking := files_without_pointer(root):
        result["agents_line"] = {"files": lacking, "line": LINE}
    return result


def _allow(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    storage = kernel.open_storage()
    overview = _overview(kernel, storage)
    ask(kernel, "Let agents read the texts of this project",
        {"project": kernel.root, "description": overview.get("description")},
        _trust_lists(storage.project))
    kernel.approvals.allow_project(kernel.root)
    return {"root": str(kernel.root), "approved": True, **overview}


def _trust_lists(project: Project, restore: Collection[str] = ()) -> dict[str, Iterable[str]]:
    """List the instances and extension sources of the project before a person trusts it."""
    instances = [f"{item.address} ({item.path}), {item.extension.ref}" for item in project.instances.values()]
    instances += [f"{item.address} ({item.path}), {item.extension_id}" for item in project.broken.values()]
    return {"instances": instances,
            "extensions": (_declared({"id": pin.id, **_origin(pin)}) + (" (restore)" if pin.id in restore else "")
                           for pin in project.config.extensions.values())}


def _revoke(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    ask(kernel, "Stop giving the texts of this project to agents", {"project": kernel.root})
    changed = kernel.approvals.revoke_project(kernel.root)
    return {"root": str(kernel.root), "approved": False, "changed": changed}


def _allow_path(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    path = real_path(Path.cwd(), args["path"])
    ask(kernel, "Let this project use this file outside it" if path.is_file() else
        "Let this project use this folder outside it and everything in it", {"project": kernel.root, "path": path})
    kernel.approvals.allow_path(kernel.root, path)
    return {"root": str(kernel.root), "path": str(path), "allowed": True}


def _revoke_path(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    path = real_path(Path.cwd(), args["path"])
    ask(kernel, "Stop this project from using an outside path", {"project": kernel.root, "path": path})
    changed = kernel.approvals.revoke_path(kernel.root, path)
    return {"root": str(kernel.root), "path": str(path), "allowed": False, "changed": changed}


def _sync(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    pins = tuple(load_config(kernel.root).extensions.values())
    ask(kernel, "Install the extensions of this project where they are missing; their code stays unapproved",
        {"project": kernel.root}, {"extensions": (_declared({"id": pin.id, **_origin(pin)}) for pin in pins)})
    results = [_restore(kernel, pin) for pin in pins]
    failed, hint = [item["id"] for item in results if item["status"] == "failed"], _not_portable(pins)
    if failed:
        raise KernelError("sync_failed", f"Could not restore: {', '.join(failed)}. {hint}".strip(), extensions=results)
    unknown = _not_compared(kernel, [
        pin for pin, item in zip(pins, results)
        if pin.digest is None and pin.source != BUNDLED and item["status"] in ("installed", "restored")])
    return {"extensions": results, **({"source_hint": hint} if hint else {}),
            **({"digest_hint": unknown} if unknown else {})}


def _setup(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    check = args.get("check", False)
    project = kernel.project()
    pins = tuple(project.config.extensions.values())
    allowed = kernel.approvals.project_allowed(kernel.root)
    report: dict[str, Any] = {"root": str(kernel.root), "check": check,
                              "allow": "allowed" if allowed else "needed"}
    extensions = [_restore(kernel, pin, mode="check") for pin in pins]
    missing = [pin for pin, item in zip(pins, extensions) if item["status"] == "needed"]
    git = _setup_git_step(kernel, project)
    update_git = git["status"] == "needed" or (git["status"] == "ready" and bool(missing))
    if not check and (not allowed or missing or update_git):
        wanted = {pin.id for pin in missing}
        lists: dict[str, Iterable[str]] = {}
        if not allowed:
            lists = _trust_lists(project, wanted)
        elif missing:
            lists["restore"] = (_declared({"id": pin.id, **_origin(pin)}) for pin in missing)
        ask(kernel, "Set up this FlowKit project", {"project": kernel.root, "description": project.config.description,
            "allow": "let agents read the texts of this project" if not allowed else None,
            "sync": "restore the listed versions without approving their code" if missing else None,
            "git": "check and set up FlowKit's merge driver and ignore its local folder" if update_git else None}, lists)
        if load_config(kernel.root) != project.config:
            raise KernelError("invalid_project", f"{PROJECT_FILE} changed during confirmation. Run: flowkit setup")
        if not allowed:
            kernel.approvals.allow_project(kernel.root)
            report["allow"] = "approved"
        kernel.require_approved()
        extensions = [_restore(kernel, pin, mode="setup") if pin.id in wanted else item
                      for pin, item in zip(pins, extensions)]
        project = kernel.project()
        if update_git:
            git = _setup_git_step(kernel, project, apply=True)
    report.update(extensions=extensions, git=git)
    report.update(_setup_questions(kernel, project, pins, extensions))
    failed = git["status"] == "failed" or any(item["status"] == "failed" for item in extensions)
    if failed and not check:
        raise KernelError("setup_failed", "Some setup steps failed. Fix the reported problems and run: flowkit setup",
                          **report)
    return report


def _setup_git_step(kernel: Kernel, project: Project, *, apply: bool = False) -> dict[str, Any]:
    """Check Git setup, and reuse the setup-git operation only when there is work to do."""
    state = kernel.open_state(kernel.open_storage(project))
    try:
        needed = state.setup_git_needed()
        if needed is None:
            return {"status": "not_a_repository"}
        if not needed:
            return {"status": "ready"}
        if not apply:
            return {"status": "needed", "command": "flowkit setup-git"}
        kernel.require_approved()
        with project_lock(kernel.root):
            result = kernel.open_state(kernel.open_storage()).setup_git()
        if "gitignore_problem" in result:
            return {"status": "failed", "problem": result["gitignore_problem"], "command": "flowkit setup-git"}
    except KernelError as exc:
        return {"status": "failed", "problem": exc.as_dict(), "command": "flowkit setup-git"}
    return {"status": "configured"}


def _setup_questions(kernel: Kernel, project: Project, pins: Sequence[ExtensionPin],
                     extensions: list[dict[str, Any]]) -> dict[str, Any]:
    """Report what a person can finish separately, using configuration and secret metadata."""
    source_hint = _not_portable(pins)
    digest_hint = _not_compared(kernel, [pin for pin, item in zip(pins, extensions)
                               if pin.digest is None and pin.source != BUNDLED
                               and item["status"] in ("installed", "restored")])
    return {"broken": [{"address": item.address, "problem": item.error.as_dict()}
                       for item in project.broken.values()],
            "warnings": [*_project_warnings(kernel, project),
                         *({"address": item.address, **warning.as_dict()} for item in project.instances.values()
                           for warning in item.warnings)],
            "secrets": [{"instance": item.address, **problem} for item in project.instances.values()
                        for problem in secret_problems(kernel, item, verify_value=False)],
            **({"source_hint": source_hint} if source_hint else {}),
            **({"digest_hint": digest_hint} if digest_hint else {})}


def _not_compared(kernel: Kernel, pins: Sequence[ExtensionPin]) -> str:
    """Say of which extensions, installed just now, nobody can tell whether their source still gives the same files."""
    found = [f"{pin.id}: digest: {kernel.store.index()[pin.ref].digest}" for pin in pins]
    return (f"{PROJECT_FILE} has no digest of the files that the project was made with, so a change at the source "
            f"would not be noticed. Look at the installed files and add under extensions: {'; '.join(found)}"
            ) if found else ""


def _restore(kernel: Kernel, pin: ExtensionPin, *, mode: Literal["sync", "check", "setup"] = "sync") -> dict[str, Any]:
    """Check or restore one extension with the same version, integrity and source rules."""
    try:
        if pin.source is not None:
            refuse_private_source(pin.source)
        _refuse_other_files(kernel, pin)
        if pin.path is not None:
            extension, status = load_pinned(pin, kernel.root, kernel.store, kernel.approvals), "working"
        elif pin.source is None or kernel.store.is_intact(pin.ref):
            extension, status = kernel.store.load(pin.ref), "present"
        else:
            _refuse_hidden_folder(kernel, pin.source)
            if mode == "check":
                return {"id": pin.id, "status": "needed", **_origin(pin), "command": "flowkit sync"}
            extension, status = fetch_and_install(kernel.store, kernel.sources, pin.source, base=kernel.root,
                                                  expected=pin.ref, digest=pin.digest)
    except KernelError as exc:
        return {"id": pin.id, "status": "failed", **(_origin(pin) if mode != "sync" else {}), "problem": exc.as_dict()}
    approved = kernel.approvals.code_approved(extension)
    return {"id": pin.id, "status": status, "version": extension.version, "code_approved": approved,
            **({"command": approval_command(extension)} if mode != "sync" and not approved else {})}


def _refuse_other_files(kernel: Kernel, pin: ExtensionPin) -> None:
    """Refuse to go on with an installed version whose files are not those that the project recorded."""
    installed = kernel.store.index().get(pin.ref)
    if pin.digest is not None and installed is not None and installed.digest != pin.digest:
        raise KernelError("version_conflict", f"{pin.ref} is installed here with other files than the project "
                          f"recorded. To get those of the project, run flowkit uninstall {pin.ref} and sync again. To "
                          f"keep those that are here, put their digest into {PROJECT_FILE}: {installed.digest}",
                          extension=pin.ref, installed=installed.digest, declared=pin.digest)


def _refuse_hidden_folder(kernel: Kernel, source: str) -> None:
    """Refuse a source that names a folder of the project but leads out of it through a link."""
    if "://" not in source and Path(os.path.abspath(kernel.root / source)).is_relative_to(kernel.root):
        Locations(kernel.root, kernel.approvals).resolve(".", source, "extension source")


_PATH = arguments({"path": text("Folder or file outside the project; relative to the current folder.")}, ["path"])
COMMANDS: tuple[Command, ...] = (
    Command("status", "Show the project, its instances and extensions, and what is broken.", arguments({}), _status),
    Command("init", "Create a project here and approve it.",
            arguments({"description": text("What the project is, in one line."),
                       "agents_file": flag(f"Add a line about FlowKit to {AGENTS}, and to {CLAUDE} if there is one, "
                                           "for agents without the plugin.")}), _init, "human", "new"),
    Command("setup", "Set up an existing project on this machine, or check what it needs.",
            arguments({"check": flag("Show what is missing without changing anything or fetching sources.")}),
            _setup, "human"),
    Command("allow", "Approve this project: its texts may be given to agents.", arguments({}), _allow, "human"),
    Command("revoke", "Withdraw the approval of this project.", arguments({}), _revoke, "human"),
    Command("allow-path", "Let this project use a folder or a file outside it.", _PATH, _allow_path, "human",
            positional=("path",)),
    Command("revoke-path", "Withdraw the approval of an outside folder or file.", _PATH, _revoke_path, "human",
            positional=("path",)),
    Command("sync", "Install the extensions this project declares from their recorded sources.", arguments({}),
            _sync, "human"),
)
