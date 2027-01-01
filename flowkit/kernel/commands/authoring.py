"""Agent commands for creating and versioning project extensions."""

from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path
import shlex
from typing import TYPE_CHECKING, Any

from ..extensions.authoring import BUMPS, fill_template, prepare_version
from ..extensions.copies import new_folder, working_path
from ..fields import name
from ..io.files import project_lock
from .base import Command, arguments, flag, text

if TYPE_CHECKING:
    from ..api import Kernel


def _result(folder: Path, ref: str, check: bool) -> dict[str, Any]:
    result: dict[str, Any] = {"extension": ref, "folder": folder.as_posix(), "valid": True, "changed": not check}
    if not check:
        source = shlex.quote(f"./{folder.as_posix()}")
        result["next"] = {"validate": f"flowkit validate {source}", "install": f"flowkit install {source}"}
    return result


def _new(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    identifier = name(args["id"], "id")
    folder = args.get("folder", f"extensions/{identifier}")
    check = args.get("check", False)
    with nullcontext() if check else project_lock(kernel.root):
        with new_folder(kernel.approvals, kernel.root, folder, check=check) as (stage, target):
            ref = fill_template(kernel.store, kernel.bundled / "authoring/template", stage, identifier,
                                args["description"])
    return _result(target.relative_to(kernel.root), ref, check)


def _version(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    target = working_path(kernel.approvals, kernel.root, args["folder"])
    check = args.get("check", False)
    with nullcontext() if check else project_lock(kernel.root):
        previous, ref = prepare_version(kernel.store, kernel.root, target, args.get("to"), args.get("bump"),
                                        check=check)
    return {"from": previous, **_result(target.relative_to(kernel.root), ref, check)}


_CHECK = flag("Validate the proposed extension without writing it.")
COMMANDS = (
    Command("new-extension", "Create a validated extension from the bundled template without installing it.",
            arguments({"id": text("Lowercase extension id."), "description": text("What the method is for."),
                       "folder": text("New project folder, by default extensions/<id>."), "check": _CHECK},
                      ["id", "description"]), _new, positional=("id",)),
    Command("extension-version", "Prepare a newer version in a working folder. Choose either to or bump.",
            arguments({"folder": text("Extension folder relative to the project root."),
                       "to": text("New exact version X.Y.Z."),
                       "bump": {**text("Part to increase. Lower parts reset to zero."), "enum": list(BUMPS)},
                       "check": _CHECK}, ["folder"]), _version, positional=("folder",)),
)
