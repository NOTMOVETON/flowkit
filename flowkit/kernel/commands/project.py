"""Commands about the project as a whole and what a person allows it to do."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..extensions.store import fetch_and_install
from ..io.files import project_lock, read_text, write_text
from ..io.paths import PROJECT_FILE
from ..project.config import ExtensionPin, load_config, new_config
from ..project.tree import Project, load_pinned
from .base import Command, arguments, text

if TYPE_CHECKING:
    from ..api import Kernel

_IGNORED = ".flowkit/"


def describe_extensions(kernel: Kernel) -> list[dict[str, Any]]:
    """Describe what the project declares under ``extensions`` and whether it can be used."""
    result = []
    for pin in load_config(kernel.root).extensions.values():
        node: dict[str, Any] = {"id": pin.id, **_origin(pin)}
        try:
            extension = load_pinned(pin, kernel.root, kernel.store, kernel.approvals)
            node.update(version=extension.version, code_approved=kernel.approvals.code_approved(extension))
        except KernelError as exc:
            node["problem"] = {"code": exc.code, "message": exc.message}
        result.append(node)
    return result


def _origin(pin: ExtensionPin) -> dict[str, Any]:
    if pin.path is not None:
        return {"working": True, "path": pin.path}
    return {"version": pin.version, **({"source": pin.source} if pin.source else {})}


def describe_instances(project: Project) -> dict[str, list[dict[str, Any]]]:
    """Describe working instances and, separately, the broken ones with the reason."""
    instances = []
    for item in project.instances.values():
        node: dict[str, Any] = {"address": item.address, "path": item.path, "extension": item.extension.ref,
                "description": item.description}
        if item.extension.origin == "working":
            node["working"] = True
        if item.warnings:
            node["warnings"] = [{"code": warning.code, "message": warning.message} for warning in item.warnings]
        instances.append(node)
    broken = [{"address": item.address, "path": item.path, "extension": item.extension_id,
               "reason": {"code": item.error.code, "message": item.error.message}}
              for item in project.broken.values()]
    return {"instances": instances, "broken": broken}


def _overview(kernel: Kernel) -> dict[str, Any]:
    project = kernel.project()
    description = {"description": project.config.description} if project.config.description else {}
    return {**description, "core": kernel.core.ref, **describe_instances(project),
            "extensions": describe_extensions(kernel)}


def _status(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    if not kernel.approvals.project_allowed(kernel.root):
        return {"root": str(kernel.root), "approved": False,
                "hint": "A person must review this project and run: flowkit allow"}
    return {"root": str(kernel.root), "approved": True, **_overview(kernel)}


def _init(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    root = kernel.root
    root.mkdir(parents=True, exist_ok=True)
    with project_lock(root):
        if os.path.lexists(root / PROJECT_FILE):
            raise KernelError("already_initialized", "flowkit.yaml already exists here. To approve it, run: "
                              "flowkit allow", root=str(root))
        ignored = _ignore_cache(root)
        write_text(root, PROJECT_FILE, new_config(args.get("description")), exclusive=True)
    kernel.approvals.allow_project(root)
    return {"root": str(root), "approved": True, "gitignore_updated": ignored}


def _ignore_cache(root: Path) -> bool:
    """Keep the machine-local cache out of git when the project lies in a repository."""
    if not any(os.path.lexists(folder / ".git") for folder in (root, *root.parents)):
        return False
    try:
        current = read_text(root, ".gitignore")
    except KernelError as exc:
        if exc.code != "missing_file":
            raise
        current = ""
    if any(line.strip().strip("/") == _IGNORED.strip("/") for line in current.splitlines()):
        return False
    separator = "" if not current or current.endswith("\n") else "\n"
    write_text(root, ".gitignore", f"{current}{separator}{_IGNORED}\n")
    return True


def _allow(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    overview = _overview(kernel)
    kernel.approvals.allow_project(kernel.root)
    return {"root": str(kernel.root), "approved": True, **overview}


def _revoke(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    changed = kernel.approvals.revoke_project(kernel.root)
    return {"root": str(kernel.root), "approved": False, "changed": changed}


def _allow_path(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    folder = Path(os.path.abspath(args["path"]))
    kernel.approvals.allow_path(kernel.root, folder)
    return {"root": str(kernel.root), "path": str(folder), "allowed": True}


def _revoke_path(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    folder = Path(os.path.abspath(args["path"]))
    changed = kernel.approvals.revoke_path(kernel.root, folder)
    return {"root": str(kernel.root), "path": str(folder), "allowed": False, "changed": changed}


def _sync(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    results = [_restore(kernel, pin) for pin in load_config(kernel.root).extensions.values()]
    failed = [item["id"] for item in results if item["status"] == "failed"]
    if failed:
        raise KernelError("sync_failed", f"Could not restore: {', '.join(failed)}.", extensions=results)
    return {"extensions": results}


def _restore(kernel: Kernel, pin: ExtensionPin) -> dict[str, Any]:
    """Make one declared extension available; a failure does not stop the others."""
    try:
        if pin.path is not None:
            extension, status = load_pinned(pin, kernel.root, kernel.store, kernel.approvals), "working"
        elif pin.source is None:
            extension, status = kernel.store.load(pin.ref), "present"
        elif kernel.store.is_intact(pin.ref):
            extension, status = kernel.store.load(pin.ref), "present"
        else:
            extension, status = fetch_and_install(kernel.store, kernel.sources, pin.source, base=kernel.root,
                                                  expected=pin.ref)
    except KernelError as exc:
        return {"id": pin.id, "status": "failed", "problem": exc.as_dict()}
    return {"id": pin.id, "status": status, "version": extension.version,
            "code_approved": kernel.approvals.code_approved(extension)}


def _setup_git(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    raise KernelError("not_implemented", "setup-git is not available yet.")


_PATH = arguments({"path": text("Folder outside the project; relative to the current folder.")}, ["path"])
COMMANDS: list[Command] = [
    Command("status", "Show the project, its instances and extensions, and what is broken.", arguments({}), _status),
    Command("init", "Create a project here and approve it.",
            arguments({"description": text("What the project is, in one line.")}), _init, "human", "new"),
    Command("allow", "Approve this project: its texts may be given to agents.", arguments({}), _allow, "human"),
    Command("revoke", "Withdraw the approval of this project.", arguments({}), _revoke, "human"),
    Command("allow-path", "Let this project use a folder outside it.", _PATH, _allow_path, "human",
            positional=("path",)),
    Command("revoke-path", "Withdraw the approval of an outside folder.", _PATH, _revoke_path, "human",
            positional=("path",)),
    Command("sync", "Install the extensions this project declares from their recorded sources.", arguments({}),
            _sync, "human"),
    Command("setup-git", "Configure git to merge FlowKit files.", arguments({}), _setup_git, "human"),
]
