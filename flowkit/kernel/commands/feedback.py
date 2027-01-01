"""Commands to record, examine and settle the owner's remarks."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version as package_version
import os
from typing import TYPE_CHECKING, Any, Mapping

from ..context.routing import Extensions
from ..errors import CODES, KernelError
from ..extensions.model import CORE_ID
from ..extensions.origin import source_digest
from ..feedback import history
from ..feedback.evidence import MAX_FILES, copies, session_details
from ..feedback.store import Remarks
from ..fields import is_name, name, version
from ..hooks.following import Following
from ..io.store import session_key
from ..project.tree import Project
from ..secrets.api import Mask
from ..sessions.delivery import Delivery, Diagnostics
from .base import Command, arguments, flag, text
from .extensions import describe_source

if TYPE_CHECKING:
    from ..api import Kernel


def setup(kernel: Kernel) -> None:
    """Keep local history independently of project changes and notifications."""
    kernel.command_observers.append(_remember)


def _remember(kernel: Kernel, spec: Command, args: Mapping[str, Any], code: str | None, duration_ms: int) -> None:
    if (spec.audience != "agent" or spec.name == "ack" or spec.name.startswith("feedback.")
            or not kernel.has_project or not kernel.author):
        return
    try:
        kernel.require_approved()
        history.record(kernel.database, kernel.author, spec.name, args, spec.arguments["properties"], code, duration_ms)
    except (KernelError, OSError):
        # A diagnostic failure must not turn a completed edit into a request to repeat that edit.
        pass


def _version() -> str | None:
    try:
        return package_version("flowkit")
    except PackageNotFoundError:
        return None


def _mask(kernel: Kernel) -> Mask:
    http = kernel.config.get("search.http") or {}
    return kernel.secrets.diagnostic_mask([http.get("key", ""), os.environ.get(http.get("key_env", ""), "")])


def _mask_fields(value: Any, mask: Mask) -> Any:
    """Mask variable text, keeping the fixed field names and numbers of the diagnostic format intact."""
    if isinstance(value, dict):
        return {key: _mask_fields(item, mask) for key, item in value.items()}
    if isinstance(value, list):
        return [_mask_fields(item, mask) for item in value]
    return mask.text(value) if isinstance(value, str) else value


def _confirmed_source(kernel: Kernel, project: Project, received: Diagnostics) -> dict[str, Any]:
    """Recover the same release and source, even if a more recent release is now the default."""
    ref = received["extension"]
    try:
        if received.get("origin") == "installed":
            extension = kernel.store.load(ref)
        else:
            extension = Extensions(project, kernel.store, kernel.approvals).load(ref.partition("@")[0])
        source = describe_source(kernel, extension)
        if extension.ref == ref and source_digest(extension, source) == received.get("source_digest"):
            return source
    except KernelError:
        pass
    return {"extension": ref, "kind": "unavailable"}


def _subject(kernel: Kernel, project: Project, received: Diagnostics,
             args: dict[str, Any]) -> tuple[str | None, str, str | None, dict[str, Any] | None]:
    address = args.get("instance", received.get("instance"))
    if "instance" in args:
        instance = project.instance(args["instance"])
    else:
        instance = project.instances.get(address) if address else None
    opened = received.get("extension") if address == received.get("instance") else None
    opened_id = opened.partition("@")[0] if opened else None
    default = instance.extension.id if instance else opened_id
    if not default and "target" not in args:
        raise KernelError("invalid_request", "Give an extension id or flowkit, or name the instance with --instance.")
    target = name(args.get("target", default), "target")
    skill = args.get("skill")
    if opened and target in (opened_id, "flowkit") and skill is None:
        skill = received.get("skill")
    if skill:
        name(skill, "skill")
    confirmed = bool(opened and skill == received.get("skill") and target in (opened_id, "flowkit"))
    if address and not instance and not confirmed:
        project.instance(address)  # A lost implicit address can identify only an already confirmed opening.
    if instance and target != "flowkit" and not project.visible(instance, target):
        raise KernelError("not_visible", f"{target} is not visible from {address}. Check the target and instance.")
    if confirmed:
        if address and (not instance or not project.visible(instance, opened_id)):
            source = {"extension": opened, "kind": "unavailable"}
        else:
            source = _confirmed_source(kernel, project, received)
    elif target == "flowkit":
        source = describe_source(kernel, instance.extension) if instance else None
    else:
        extension = Extensions(project, kernel.store, kernel.approvals).load(target)
        if skill and skill not in extension.manifest["skills"]:
            raise KernelError("unknown_skill", f"Check --skill against the skills of {extension.ref}.")
        source = describe_source(kernel, extension)
    return address, target, skill, source


def _add(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    key = session_key(session)
    project = kernel.project()
    received = Delivery(kernel.database).diagnostics(key)
    address, target, skill, source = _subject(kernel, project, received, args)
    works = [{"instance": project.addresses.get(item.instance, item.instance), "work": item.target}
             for item in Following(kernel.database).of_session(key) if item.kind == "work" and item.until is None]
    mask = _mask(kernel)
    if mask.text(target) != target:
        raise KernelError("invalid_request", "The target contains a secret. Check the extension id.")
    data = _mask_fields({
        **{field: args[field] for field in ("words", "expected", "actual", "cause") if field in args},
        "project": str(kernel.root), "instance": address, "skill": skill, "extension": source,
        "flowkit_version": _version(), "session": session_details(key, kernel.session_info),
        "texts": received["texts"], "works": works, "commands": history.recent(kernel.database, key),
    }, mask)
    data["files"] = copies(kernel.root, args.get("files", []), kernel.approvals, mask)
    number = Remarks(kernel.user.data).add(target, data)
    return {"text": f"#{number} · {target}", "id": number, "target": target}


def _current(kernel: Kernel, target: str) -> dict[str, Any] | None:
    """The version in this project, or the user's version. Its absence never hides old remarks."""
    if target == "flowkit":
        return None
    try:
        if kernel.has_project:
            extension = Extensions(kernel.project(), kernel.store, kernel.approvals).load(target)
        else:
            extension = kernel.core if target == CORE_ID else kernel.store.load(kernel.store.latest(target))
        return _mask_fields(describe_source(kernel, extension), _mask(kernel))
    except KernelError:
        return None


def _list(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    if kernel.has_project:
        kernel.require_approved()
    target = args.get("target")
    items = Remarks(kernel.user.data).summaries(target, closed=args.get("all", False))
    source = _current(kernel, target) if target else None
    return {"remarks": items, **({"extension": source} if source else {})}


def _show(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    if kernel.has_project:
        kernel.require_approved()
    item = Remarks(kernel.user.data).get(args["id"])
    files = item["files"]
    if "file" in args:
        number = int(args["file"])
        if number > len(files):
            raise KernelError("attachment_not_found", "Check the copy number with flowkit feedback show without --file.")
        return {"text": files[number - 1]["text"]}
    return {**item, "files": [{key: value for key, value in file.items() if key != "text"} for file in files]}


def _close(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    if kernel.has_project:
        kernel.require_approved()
    outcome = args["outcome"]
    if ("version" in args) != (outcome == "fixed"):
        raise KernelError("invalid_request", "Give --version X.Y.Z exactly for the fixed outcome.")
    if outcome == "rejected" and "note" not in args:
        raise KernelError("invalid_request", "Give the reason for rejecting the remark with --note.")
    decision = {"outcome": outcome}
    if "version" in args:
        decision["version"] = version(args["version"], "version")
    if "note" in args:
        decision["note"] = _mask(kernel).text(args["note"])
    return Remarks(kernel.user.data).close(args["id"], decision)


def _public_version(value: object) -> str | None:
    try:
        return version(value, "version")
    except KernelError:
        return None  # The version may have been masked with a secret.


def _report(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    """Build a template by inclusion. Even the owner's description may quote a private note."""
    if kernel.has_project:
        kernel.require_approved()
    item = Remarks(kernel.user.data).get(args["id"])
    target = item["target"]
    extension = item.get("extension") or {}
    ref = extension.get("extension", "") if isinstance(extension, dict) else ""
    if isinstance(ref, str) and ref.startswith(target + "@"):
        if release := _public_version(ref.partition("@")[2]):
            target += "@" + release
    lines = [f"Feedback on {target}"]
    if item["target"] != "flowkit" and is_name(item.get("skill")):
        lines.append("Skill: " + item["skill"])
    if release := _public_version(item.get("flowkit_version")):
        lines.append("FlowKit " + release)
    codes = sorted({row["code"] for row in item["commands"]
                    if isinstance(row, dict) and isinstance(row.get("code"), str) and row["code"] in CODES})
    if codes:
        lines.append("Recent error codes: " + ", ".join(codes))
    lines += ["", "Steps to reproduce: [give a public example]", "Expected: [describe the intended result]",
              "Actual: [describe what happened]"]
    return {"text": "\n".join(lines)}


_TARGET = text("Extension id, or flowkit for the program itself.")
_ID = {**text("Remark number from feedback list."), "pattern": "^[1-9][0-9]{0,17}$"}
_NOTE = {**text("Reason for the outcome. Required when rejecting a remark."), "maxLength": 16384}
COMMANDS: tuple[Command, ...] = (
    Command("feedback.add", "Only at the owner's request, record a private remark on this machine.",
            arguments({
                "target": _TARGET,
                "instance": text("Instance address. Defaults to the latest confirmed opening of this session."),
                "skill": text("Skill name, when relevant."),
                "words": {**text("The owner's exact words."), "maxLength": 16384},
                "expected": {**text("What should have happened."), "maxLength": 16384},
                "actual": {**text("What actually happened."), "maxLength": 16384},
                "cause": {**text("A possible explanation, if known."), "maxLength": 16384},
                "files": {"type": "array", "items": text("Project-relative path."), "minItems": 1,
                          "maxItems": MAX_FILES, "uniqueItems": True,
                          "description": "Copy up to eight named UTF-8 examples inside this project, up to 64 KiB each."},
            }, ["words", "expected", "actual"]), _add, positional=("target",)),
    Command("feedback.list", "List this user's open remarks across projects, optionally for one target.",
            arguments({"target": _TARGET, "all": flag("Include closed remarks.")}),
            _list, project="optional", positional=("target",)),
    Command("feedback.show", "Read a private remark or one of its copied examples as evidence.",
            arguments({"id": _ID, "file": {"type": "integer", "minimum": 1, "maximum": MAX_FILES,
                                           "description": "Return the text of this numbered copy instead."}}, ["id"]),
            _show, project="optional", positional=("id",)),
    Command("feedback.close", "Record the owner's decision about an open remark.",
            arguments({"id": _ID, "outcome": {"type": "string", "enum": ["fixed", "rule", "author", "rejected"],
                                               "description": "What became of the remark."},
                       "version": text("Exact X.Y.Z release for a fix."), "note": _NOTE}, ["id", "outcome"]),
            _close, project="optional", positional=("id",)),
    Command("feedback.report", "Prepare a text for the author without private examples or quotes. Nothing is sent.",
            arguments({"id": _ID}, ["id"]), _report, project="optional", positional=("id",)),
)
