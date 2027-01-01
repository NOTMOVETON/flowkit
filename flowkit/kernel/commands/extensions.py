"""Commands that install, copy, approve and connect extensions."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..extensions.approvals import approval_command
from ..extensions.copies import copy_installed
from ..extensions.model import CORE_ID, Extension
from ..extensions.origin import describe_installed, source_description
from ..extensions.store import fetch_and_install
from ..fields import split_ref
from ..io.files import project_lock
from ..io.paths import join, real_path, within
from ..operations.upgrade import upgrade, upgrade_target
from ..project.connect import connect, disconnect, plan_disconnect
from ..project.mapfile import MAP_FILE
from ..project.tree import Instance
from ..sessions.homes import settle_home
from ..storage.api import NoteMove, StorageService, Transferred
from .base import Command, arguments, flag, text
from .consent import ask, code_lists, extension_facts
from .programs import services_left
from .project import describe_extensions
from .storage import open_storage

if TYPE_CHECKING:
    from ..api import Kernel


def _approved(extension: Extension) -> dict[str, list[dict[str, Any]]]:
    """List the code that an approval covers."""
    programs = [{"name": key, "description": node["description"], "run": node["run"]}
                for key, node in extension.programs.items()]
    return {"approved_operations": [{"name": key, "description": node["description"], "handler": node["handler"]}
                                    for key, node in extension.operations.items()],
            **({"approved_programs": programs} if programs else {})}


def describe_source(kernel: Kernel, extension: Extension) -> dict[str, Any]:
    """Describe the loaded extension's source and its contact for feedback."""
    return source_description(kernel.store, kernel.sources, extension)


def _list(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    installed = []
    for record in kernel.store.index().values():
        node: dict[str, Any] = {"extension": record.ref, "source": record.source}
        origin = describe_installed(kernel.sources, record)
        try:
            extension = kernel.store.load(record.ref)
            node.update(description=extension.description, skills=list(extension.manifest["skills"]),
                        code_approved=kernel.approvals.code_approved(extension))
            if "feedback" in extension.manifest:
                node["feedback"] = extension.manifest["feedback"]
            if extension.modified:
                node["modified"] = True
        except KernelError as exc:
            node["problem"] = {"code": exc.code, "message": exc.message}
        installed.append({**node, **origin})
    result: dict[str, Any] = {"core": kernel.core.ref, "installed": installed}
    known = {split_ref(ref)[0] for ref in kernel.store.index()}
    available = [_available(kernel, extension) for extension in kernel.store.bundled() if extension.id not in known]
    if available:
        result["available"] = available
    if kernel.has_project and kernel.approvals.project_allowed(kernel.root):
        result["project"] = describe_extensions(kernel, with_sources=True)
    result["core_source"] = describe_source(kernel, kernel.core)
    return result


def _available(kernel: Kernel, extension: Extension) -> dict[str, Any]:
    """Describe an extension that comes with FlowKit and is not installed yet."""
    return {"extension": extension.ref, "description": extension.description,
            "install": f"flowkit install bundled:{extension.id}", **describe_source(kernel, extension)}


def _validate(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    folder = Path(os.path.abspath(args["folder"]))
    extension = kernel.store.read_folder(folder)
    counted = ("skills", "operations", "programs", "secrets", "types", "relations", "state")
    return {"valid": True, "extension": extension.ref, "description": extension.description,
            **{group: list(extension.manifest[group]) for group in counted}}


def _connect(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    with project_lock(kernel.root):
        done = connect(kernel.root, args["extension"], args["folder"], args.get("name"), kernel.store,
                       kernel.approvals, args.get("description"))
        moved = {**_follow_folder(kernel, done.instance), **done.moved}
        transferred = _take_over(kernel, done.instance.address)
        if transferred:
            _follow_folder(kernel, done.instance)  # A later move is recognized by the notes it has now.
        transferred.update(_refresh_git(kernel))
    instance = done.instance
    result: dict[str, Any] = {"address": instance.address, "path": instance.path,
                              "extension": instance.extension.ref, "reconnected": done.reconnected}
    if instance.extension.origin == "working":
        result["working"] = True
    result.update(_initialize(instance))
    result.update(_moved(kernel, moved))
    result.update(transferred)
    if done.notices:
        result["notices"] = list(done.notices)
    return result


def _follow_folder(kernel: Kernel, instance: Instance) -> dict[str, str]:
    """Let what is kept for an instance follow its folder if that was moved. Return the change of its address."""
    if not kernel.database.exists:
        return {}  # Nothing was ever kept.
    storage = open_storage(kernel)
    try:
        former = settle_home(kernel, instance, storage.maps.of(instance))
    except KernelError:
        return {}  # The instance is connected all the same, and its next check tries again.
    return {former: instance.address} if former and former not in storage.project.addresses.values() else {}


def _refresh_git(kernel: Kernel) -> dict[str, Any]:
    """Bring the list for git up to date. Another instance always changes it, so only a failure is worth telling."""
    done = kernel.open_state(kernel.open_storage()).refresh_git()
    return {"git_problem": done["git_problem"]} if "git_problem" in done else {}


def _around(storage: StorageService, address: str) -> Instance | None:
    """Return the working instance whose folder encloses the one at an address."""
    outer = storage.project.owner_of_path(storage.project.path_of(address), but=address)
    return storage.project.instances.get(outer) if outer else None


def _take_over(kernel: Kernel, address: str) -> dict[str, Any]:
    """Hand the notes that the enclosing instance has in the new folder over to the new instance."""
    storage = open_storage(kernel)
    outer = _around(storage, address)
    if outer is None:
        return {}
    try:
        moves = storage.enclosed(outer, storage.project.instance(address))
        return _handed_over(storage, outer.address, storage.transfer(moves, folders=True))
    except KernelError as exc:
        # The instance is connected all the same; check lists the files that both maps have and what to do.
        return {"transfer_problem": exc.as_dict()}


def _handed_over(storage: StorageService, other: str, done: Transferred, key: str = "from") -> dict[str, Any]:
    if not done.names:
        return {}
    return {"transferred": {key: other, "notes": len(done.names), "references": done.references,
                            **({"renamed": done.renamed} if done.renamed else {})}, **storage.not_checked()}


def _give_back(kernel: Kernel, address: str, merge: bool) -> dict[str, Any]:
    """Hand the notes of an instance over to the one around it, or say what becomes of them."""
    storage = open_storage(kernel)
    outer = _around(storage, address)
    if outer is None:
        if merge:
            raise KernelError("invalid_request", f"No working instance encloses {address}, so there is none to merge "
                              "its notes into.", address=address)
        return {}
    if merge:
        inner = storage.project.instance(address)
        moves = [NoteMove(inner, path, outer, within(outer.path, join(inner.path, path)))
                 for path in storage.maps.of(inner).files]
        return _handed_over(storage, outer.address, storage.transfer(moves, folders=True), "to")
    content = storage.maps.all().get(address)
    if content is None or not content.files:
        return {}
    return {"notes_left": {"count": len(content.files), "now_unregistered_in": outer.address,
                           "hint": f"The notes keep their entries only in {MAP_FILE} of the folder. Connect it again "
                                   "to use them, or connect and then disconnect with merge_into_parent."}}


def _initialize(instance: Instance) -> dict[str, str]:
    """Name the skill for getting to know an instance: its own one, else that of Core."""
    skill = instance.extension.manifest.get("initialize")
    rules = instance.config.skills.get(skill) if skill else None
    if skill and (rules is None or rules.enabled):
        return {"initialize": f"{instance.address}.{skill}"}
    return {"initialize": f"ext:{CORE_ID}.initialize", "initialize_from": instance.address}


def _disconnect(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    with project_lock(kernel.root):
        left = services_left(kernel, kernel.project(), args["address"])
        # Before notes are handed over, so that a refusal leaves them where they are.
        plan_disconnect(kernel.root, args["address"], kernel.store, kernel.approvals)
        notes = _give_back(kernel, args["address"], args.get("merge_into_parent", False))
        done = disconnect(kernel.root, args["address"], kernel.store, kernel.approvals)
        notes.update(_refresh_git(kernel))
    return {"address": args["address"], "path": done.path, "connected": False, **notes, **left,
            **({"extension_removed": done.extension} if done.extension else {}), **_moved(kernel, done.moved)}


def _moved(kernel: Kernel, addresses: dict[str, str]) -> dict[str, Any]:
    """Report instances that have another address now and the references that ``relink`` has to correct."""
    if not addresses:
        return {}
    storage = open_storage(kernel)
    return {"addresses_changed": addresses, "stale_references": storage.count_references(addresses),
            **storage.not_checked()}


def _install(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    extension, status = fetch_and_install(
        kernel.store, kernel.sources, args["source"], base=Path.cwd(),
        agree=lambda found, source: ask(
            kernel, "Install this extension for all your projects and let agents run its operations as programs on "
            "this computer", extension_facts(found, source), code_lists(found)))
    kernel.approvals.approve_code(extension)
    record = kernel.store.index()[extension.ref]
    return {"extension": extension.ref, "description": extension.description, "status": status,
            "source": record.source, "digest": record.digest, **_approved(extension)}


def _copy(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    with project_lock(kernel.root):
        return copy_installed(kernel.store, kernel.sources, kernel.approvals, kernel.root,
                              args["extension"], args["folder"])


def _uninstall(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    ref = kernel.store.resolve(args["extension"])
    ask(kernel, "Remove this extension for all your projects; those that use it will report it as missing",
        {"extension": ref, "source": kernel.store.index()[ref].source})
    kernel.store.uninstall(ref)
    kernel.approvals.revoke_code(ref)
    return {"extension": ref, "installed": False}


def _selected(args: dict[str, Any]) -> Path | None:
    """Return the working folder to approve, or ``None`` when an installed version is named."""
    if ("path" in args) == ("extension" in args):
        raise KernelError("invalid_request", "Name either an installed extension or a working folder with path.")
    return real_path(Path.cwd(), args["path"]) if "path" in args else None


def _approve(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    folder = _selected(args)
    if folder is not None:
        extension = kernel.store.load_folder(folder)
        ask(kernel, "Let agents run the operations of this folder as programs on this computer, now and after any "
            "change in it", extension_facts(extension), code_lists(extension))
        kernel.approvals.approve_folder(folder)
        return {"path": str(folder), "extension": extension.ref, "approved": True,
                **_approved(extension)}
    extension = kernel.store.load(kernel.store.resolve(args["extension"]))
    ask(kernel, "Let agents run these operations as programs on this computer", extension_facts(extension),
        code_lists(extension))
    kernel.approvals.approve_code(extension)
    return {"extension": extension.ref, "digest": extension.digest, "approved": True,
            **_approved(extension)}


def _unapprove(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    folder = _selected(args)
    if folder is not None:
        ask(kernel, "Stop agents from running the operations of this folder", {"folder": folder})
        return {"path": str(folder), "approved": False, "changed": kernel.approvals.revoke_folder(folder)}
    ref = kernel.store.resolve(args["extension"])
    ask(kernel, "Stop agents from running the operations of this extension", {"extension": ref})
    return {"extension": ref, "approved": False, "changed": kernel.approvals.revoke_code(ref)}


def _upgrade(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    pin, target = upgrade_target(kernel, args["extension"], args.get("to"))
    if target.version != pin.version:
        migrates = "; its operation migrate may change their state" if "migrate" in target.manifest else ""
        approval = None if kernel.approvals.code_approved(target) else (
            f"not given by this yes. Its code runs only after: {approval_command(target)}")
        ask(kernel, f"Switch the instances of an extension in this project to another version{migrates}",
            {"project": kernel.root, "from": pin.ref, **extension_facts(target), "approval of its code": approval},
            code_lists(target))
    with project_lock(kernel.root):
        return upgrade(kernel, args["extension"], target.version)


_INSTALLED = text("Installed extension: id or id@version.")
_CODE = arguments({"extension": _INSTALLED, "path": text("Working folder of an extension instead.")})
COMMANDS: tuple[Command, ...] = (
    Command("extensions", "List installed extensions, those this project declares and those that come with FlowKit.",
            arguments({}), _list, project="optional"),
    Command("validate", "Check that an extension folder is well formed.",
            arguments({"folder": text("Extension folder; relative to the current folder.")}, ["folder"]), _validate,
            project="optional", positional=("folder",)),
    Command("connect", "Connect a folder of this project as an instance of an extension.",
            arguments({
                "extension": text(f"{CORE_ID}, id, id@version, or the path of a working extension folder relative to "
                                  "the project, such as ./my-extension."),
                "folder": text("Instance folder relative to the project; created when missing."),
                "name": text("Name in addresses; by default the last part of the folder."),
                "description": text("What the instance is for, in one line; lists show it."),
            }, ["extension", "folder"]), _connect, positional=("extension", "folder")),
    Command("disconnect", "Remove an instance from the project, and its extension when nothing else uses it. The "
            "folder stays as it is.",
            arguments({"address": text("Instance address."),
                       "merge_into_parent": flag("Hand its notes over to the instance around it, with ids, links and "
                                                 "editions.")},
                      ["address"]), _disconnect, positional=("address",)),
    Command("install", "Install an extension for all projects of this user and approve its code.",
            arguments({"source": text("Folder, git+<url>[@ref][#folder] or bundled:<id>.")}, ["source"]), _install,
            "human", "optional", ("source",)),
    Command("copy-extension", "Make an editable copy of an installed version in a new project folder.",
            arguments({"extension": _INSTALLED,
                       "folder": text("New destination folder relative to the project root.")}, ["extension", "folder"]),
            _copy, positional=("extension", "folder")),
    Command("uninstall", "Remove an installed extension version.",
            arguments({"extension": _INSTALLED}, ["extension"]), _uninstall, "human", "optional", ("extension",)),
    Command("approve", "Let the operations of an extension run.", _CODE, _approve, "human", "optional",
            ("extension",)),
    Command("unapprove", "Withdraw the approval of extension code.", _CODE, _unapprove, "human", "optional",
            ("extension",)),
    Command("upgrade", "Switch the instances of an extension to another version.",
            arguments({"extension": text("Extension id."),
                       "to": text("Target version; by default the newest installed one.")},
                      ["extension"]), _upgrade, "human", positional=("extension",)),
)
