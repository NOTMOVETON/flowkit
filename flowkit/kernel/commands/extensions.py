"""Commands that install, copy, approve and connect extensions."""

from __future__ import annotations

import os
import shlex
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..extensions.approvals import approval_command
from ..extensions.copies import copy_installed
from ..extensions.model import CORE_ID, Extension
from ..extensions.origin import describe_installed, source_description
from ..extensions.sources import Fetched
from ..extensions.store import Installed
from ..fields import local_name, split_ref, version, version_key
from ..io.files import project_lock
from ..io.paths import join, real_path, within
from ..operations.upgrade import current_pin, upgrade, upgrade_target
from ..project.config import ExtensionPin, instance_path, load_config
from ..project.connect import check_install_pin, connect, disconnect, plan_disconnect
from ..project.mapfile import MAP_FILE
from ..project.tree import Instance
from ..sessions.homes import settle_home
from ..storage.api import NoteMove, StorageService, Transferred
from .base import Command, arguments, command_line, flag, text
from .consent import ask, code_lists, extension_facts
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
    return _connect_folder(kernel, args["extension"], args["folder"], args)


def _connect_folder(kernel: Kernel, reference: str, folder: str, args: dict[str, Any],
                    installed: Extension | None = None) -> dict[str, Any]:
    kernel.require_approved()
    with project_lock(kernel.root):
        done = connect(kernel.root, reference, folder, args.get("name"), kernel.store,
                       kernel.approvals, args.get("description"), installed=installed)
        if done.unchanged:
            instance = done.instance
            return {"address": instance.address, "path": instance.path, "extension": instance.extension.ref,
                    "status": "unchanged", **_initialize(instance)}
        moved = {**_follow_folder(kernel, done.instance), **done.moved}
        transferred = _take_over(kernel, done.instance.address)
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
        # Before notes are handed over, so that a refusal leaves them where they are.
        plan_disconnect(kernel.root, args["address"], kernel.store, kernel.approvals)
        notes = _give_back(kernel, args["address"], args.get("merge_into_parent", False))
        done = disconnect(kernel.root, args["address"], kernel.store, kernel.approvals)
        notes.update(_refresh_git(kernel))
    return {"address": args["address"], "path": done.path, "connected": False, **notes,
            **({"extension_removed": done.extension} if done.extension else {}), **_moved(kernel, done.moved)}


def _moved(kernel: Kernel, addresses: dict[str, str]) -> dict[str, Any]:
    """Report instances that have another address now and the references that ``relink`` has to correct."""
    if not addresses:
        return {}
    storage = open_storage(kernel)
    return {"addresses_changed": addresses, "stale_references": storage.count_references(addresses),
            **storage.not_checked()}


def _publish(kernel: Kernel, extension: Extension, fetched: Fetched) -> dict[str, Any]:
    """Install exactly the files shown to the person and approve their code."""
    installed, status = kernel.store.publish(extension, fetched.source, fetched.relative)
    result = {"extension": extension.ref, "description": extension.description, "status": status}
    try:
        if installed.digest != extension.digest:
            raise KernelError("extension_integrity", f"{extension.ref} changed. Check its files and install again.")
        kernel.approvals.approve_code(installed)
        record = kernel.store.index()[extension.ref]
    except KernelError as exc:
        raise _after_install(exc, result) from exc
    return {**result, "source": record.source, "digest": record.digest, **_approved(extension)}


def _after_install(exc: KernelError, installation: dict[str, Any]) -> KernelError:
    return KernelError(exc.code, f"{installation['extension']} is installed. {exc.message}",
                       **exc.details, installation=installation)


def _install(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    folder = None
    if "connect" in args:
        kernel.require_approved()
        folder = instance_path(args["connect"], "instance folder")
        if "name" in args:
            local_name(args["name"], "instance name")
    elif "name" in args or "description" in args:
        raise KernelError("invalid_request", "Use --name and --description only with --connect <folder>.")
    with kernel.sources.fetch(args["source"], base=Path.cwd()) as fetched:
        with kernel.store.stage(fetched.folder, fetched.source) as extension:
            action = "Install this extension for all your projects and let agents run its code on this computer"
            facts = extension_facts(extension, fetched.source)
            if folder:
                check_install_pin(load_config(kernel.root), extension)
                action = "Install for all projects, approve the code for agents and connect this project folder"
                facts.update(project=kernel.root, folder=folder, name=args.get("name"),
                             instance_description=args.get("description"))
            ask(kernel, action, facts, code_lists(extension))
            result = _publish(kernel, extension, fetched)
    if folder:
        try:
            result["connection"] = _connect_folder(kernel, extension.ref, folder, args, extension)
        except KernelError as exc:
            raise _after_install(exc, result) from exc
    return result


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
        ask(kernel, "Let agents run code from this folder on this computer, now and after any change in it",
            extension_facts(extension), code_lists(extension))
        kernel.approvals.approve_folder(folder)
        return {"path": str(folder), "extension": extension.ref, "approved": True,
                **_approved(extension)}
    extension = kernel.store.load(kernel.store.resolve(args["extension"]))
    ask(kernel, "Let agents run the code of this extension on this computer", extension_facts(extension),
        code_lists(extension))
    kernel.approvals.approve_code(extension)
    return {"extension": extension.ref, "digest": extension.digest, "approved": True,
            **_approved(extension)}


def _unapprove(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    folder = _selected(args)
    if folder is not None:
        ask(kernel, "Stop agents from running the code of this folder", {"folder": folder})
        return {"path": str(folder), "approved": False, "changed": kernel.approvals.revoke_folder(folder)}
    ref = kernel.store.resolve(args["extension"])
    ask(kernel, "Stop agents from running the code of this extension", {"extension": ref})
    return {"extension": ref, "approved": False, "changed": kernel.approvals.revoke_code(ref)}


def _upgrade(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    pin = current_pin(kernel, args["extension"])
    to = version(args["to"], "to") if "to" in args else None
    if "source" not in args:
        target = upgrade_target(kernel, pin, to)
        return _switch(kernel, args, pin, target, kernel.store.index()[target.ref])
    with kernel.sources.fetch(args["source"], base=Path.cwd(), extension_id=pin.id) as fetched:
        with kernel.store.stage(fetched.folder, fetched.source, expected=f"{pin.id}@{to}" if to else None,
                                preview=args.get("check", False)) as target:
            if target.id != pin.id:
                raise KernelError("source_mismatch", f"Expected {pin.id}, but the source provides {target.ref}.",
                                  expected=pin.id, actual=target.ref)
            if not to and version_key(target.version) < version_key(pin.version):
                raise KernelError("invalid_request", f"{target.ref} is older than {pin.ref}. "
                                  f"To go back explicitly, add --to {target.version}.")
            if target.version == pin.version and pin.digest and pin.digest != target.digest:
                raise KernelError("source_mismatch", f"Use the files recorded for {pin.ref} or publish a new version.")
            known = kernel.store.matching(target)
            record = known or Installed(target.ref, fetched.source, target.digest, "", fetched.relative)
            present = known and kernel.store.is_intact(target.ref)
            return _switch(kernel, args, pin, target, record, None if present else fetched)


def _switch(kernel: Kernel, args: dict[str, Any], pin: ExtensionPin, target: Extension, record: Installed,
            install: Fetched | None = None) -> dict[str, Any]:
    """Let one decision cover the exact version, any installation and the migration."""
    changes = target.version != pin.version
    if args.get("check"):
        result = upgrade(kernel, pin, target, preview=record)
        if changes or install:
            apply = {"extension": pin.id, "to": target.version}
            if "source" in args:
                apply["source"] = args["source"]
            if not install and changes and not kernel.approvals.code_approved(target):
                result["approve"] = approval_command(target)
            command = command_line(_UPGRADE, apply)
            if Path.cwd() != kernel.root:
                command += " --root " + shlex.quote(str(kernel.root))
            result.update(install=bool(install), command=command)
        return result

    installation = None
    if changes or install:
        action = "Switch the instances of an extension in this project to another version"
        approval = None
        if install:
            action = "Install for all projects and approve the code for agents"
            if changes:
                action = "Install for all projects, approve the code for agents and switch all instances here"
        elif not kernel.approvals.code_approved(target):
            approval = f"not given by this yes. Its code runs only after: {approval_command(target)}"
        if changes and "migrate" in target.manifest:
            action += "; its operation migrate may change their state"
        ask(kernel, action, {"project": kernel.root, "from": pin.ref,
                            **extension_facts(target, install.source if install else None),
                            "approval of its code": approval}, code_lists(target))
        if install:
            installation = _publish(kernel, target, install)
    try:
        kernel.require_approved()
        with project_lock(kernel.root):
            result = upgrade(kernel, pin, target)
    except KernelError as exc:
        if installation:
            raise _after_install(exc, installation) from exc
        raise
    return {**result, **({"installation": installation} if installation else {})}


_SOURCE = text("Folder, git+<url>[@ref][#folder] or bundled:<id>.")
_NAME = text("Name in addresses; by default the last part of the folder.")
_DESCRIPTION = text("What the instance is for, in one line; lists show it.")
_INSTALLED = text("Installed extension: id or id@version.")
_CODE = arguments({"extension": _INSTALLED, "path": text("Working folder of an extension instead.")})
_UPGRADE = Command("upgrade", "Switch the instances of an extension to another version.",
        arguments({"extension": text("Extension id."),
                   "to": text("Exact target version; required to go backwards."),
                   "source": text("Use this install source instead of choosing the newest installed version."),
                   "check": flag("Plan without installing, running migrations or writing project files.")},
                  ["extension"]), _upgrade, "human", positional=("extension",))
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
                "name": _NAME,
                "description": _DESCRIPTION,
            }, ["extension", "folder"]), _connect, positional=("extension", "folder")),
    Command("disconnect", "Remove an instance from the project, and its extension when nothing else uses it. The "
            "folder stays as it is.",
            arguments({"address": text("Instance address."),
                       "merge_into_parent": flag("Hand its notes over to the instance around it, with ids, links and "
                                                 "editions.")},
                      ["address"]), _disconnect, positional=("address",)),
    Command("install", "Install an extension for all projects of this user and approve its code.",
            arguments({"source": _SOURCE, "connect": text("Also connect this version to a project folder."),
                       "name": _NAME, "description": _DESCRIPTION}, ["source"]), _install,
            "human", "optional", ("source",)),
    Command("copy-extension", "Make an editable copy of an installed version in a new project folder.",
            arguments({"extension": _INSTALLED,
                       "folder": text("New destination folder relative to the project root.")}, ["extension", "folder"]),
            _copy, positional=("extension", "folder")),
    Command("uninstall", "Remove an installed extension version.",
            arguments({"extension": _INSTALLED}, ["extension"]), _uninstall, "human", "optional", ("extension",)),
    Command("approve", "Let the operations and programs of an extension run.", _CODE, _approve, "human", "optional",
            ("extension",)),
    Command("unapprove", "Withdraw the approval of extension code.", _CODE, _unapprove, "human", "optional",
            ("extension",)),
    _UPGRADE,
)
