"""The single agent-facing request boundary shared by interactive clients."""

from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path
import stat

from . import context, knowledge, packages, services
from .context.document import fenced_yaml
from .files import dump_yaml, project_lock
from .model import EngineError, Project
from .validation import validate


def discover(path: Path) -> Path | None:
    """Return the nearest project root, never skipping an invalid inner marker."""
    try:
        here = Path(path).resolve(strict=True)
        if not here.is_dir():
            here = here.parent
        for directory in (here, *here.parents):
            try:
                marker = (directory / "flowkit.yaml").lstat()
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(marker.st_mode) or marker.st_nlink != 1:
                raise EngineError("invalid_project", "flowkit.yaml must be a regular, unlinked file.")
            return directory
    except (OSError, RuntimeError, ValueError) as exc:
        raise EngineError("invalid_path", "Cannot discover a project at this location.") from exc
    return None


def _tool(description: str, properties: dict, *required: str) -> dict:
    return {"description": description, "inputSchema": {
        "type": "object", "properties": properties, "required": list(required), "additionalProperties": False,
    }}


def _name(description: str) -> dict:
    return {"type": "string", "pattern": r"\S", "description": description}


_INSTANCE = _name("Exact instance address in the selected project.")
_ADDRESS = _name("Exact address from the project map or a declared skill route.")
_INPUTS = {"type": "object", "description": "Values matching the selected input contract."}
TOOLS = {
    "open": _tool(
        "Open the project, a space, instance or skill. For a registered assignment pass its ID alone.",
        {
            "address": _ADDRESS,
            "assignment_id": _name("Open assigned inputs and method as the registered executor."),
            "inputs": _INPUTS,
            "full": {"type": "boolean", "description": "Repeat all applicable context."},
            "mode": {"enum": ["open", "delegated"], "type": "string",
                     "description": "Use delegated for a new worker's explicit context."},
            "limit_bytes": {"type": "integer", "minimum": 1, "description": "Reject oversized text intact."},
        },
    ),
    "brief": _tool("Read the public contract of a skill or operation.", {"address": _ADDRESS}, "address"),
    "reset": _tool("Forget prior context deliveries for this session after losing history.", {}),
    "state": _tool("Read an instance's current state and revision.", {"instance": _INSTANCE}, "instance"),
    "call": _tool(
        "Execute an approved extension operation. Retry with the identical request ID after a lost reply.",
        {
            "instance": _INSTANCE,
            "operation": _name("Local operation name declared by the extension."),
            "inputs": _INPUTS,
            "request_id": _name("Stable idempotency key for this change."),
            "expected_revision": {"type": "integer", "minimum": 0},
        },
        "instance", "operation", "inputs", "request_id", "expected_revision",
    ),
    **services.SERVICES_TOOLS,
    **knowledge.KNOWLEDGE_TOOLS,
}
_ACK = _tool("Internal transport acknowledgment.", {"delivered": {"type": "object"}}, "delivered")


def _open(project: Project, session: str, name: str, arguments: dict) -> dict:
    options = dict(arguments)
    assignment = None
    if "assignment_id" in options:
        if options.keys() & {"address", "inputs", "mode"}:
            raise EngineError("invalid_request", "An assignment supplies its address, mode and inputs.")
        assignment = services.assignment_for_open(project, session, options.pop("assignment_id"))
        options.update(address=assignment["address"], inputs=assignment["inputs"],
                       mode="delegated" if assignment["delegated"] else "open")
    if name == "brief":
        options["mode"] = "brief"
    if not options.get("address") and ("inputs" in options or options.get("mode") == "delegated"):
        raise EngineError("invalid_request", "Provide a skill address for inputs or delegation.")
    store = services.SessionStore(project.root)
    result = context.assemble(project, received=store.received(session), **options)
    response = {"text": result.text, "sources": result.sources}
    if assignment is not None:
        details = {"assignment_id": assignment["id"], "revision": assignment["revision"],
                   "status": assignment["status"]}
        for key in ("problem", "attachments"):
            if key in assignment:
                details[key] = assignment[key]
        response.update(details)
        response["text"] = f"## Assignment\n\n{fenced_yaml(dump_yaml(details))}\n\n{result.text}"
        size = len(response["text"].encode("utf-8"))
        if "limit_bytes" in options and size > options["limit_bytes"]:
            raise EngineError("context_overflow", "The assignment exceeds the requested context limit.",
                              size_bytes=size, limit_bytes=options["limit_bytes"])
    if result.delivered:
        response["delivered"] = store.prepare(session, result.delivered)
    return response


def _run(root: Path, session_id: str, operation: str, args: dict) -> dict:
    if not isinstance(operation, str) or operation not in (*TOOLS, "acknowledge"):
        raise EngineError("unknown_operation", "Choose an operation from the engine tool catalog.")
    services.validate_session(session_id)
    spec = _ACK if operation == "acknowledge" else TOOLS[operation]
    validate(spec["inputSchema"], args, label=operation)
    if discover(root) != root:
        raise EngineError("project_not_found", "Select the directory containing flowkit.yaml.")
    if operation in {"acknowledge", "reset"}:
        store = services.SessionStore(root)
        if operation == "reset":
            store.reset(session_id)
        else:
            store.acknowledge(session_id, args["delivered"])
        return {}

    # A release selection may not change while committing an effect against that selection.
    lock = operation in knowledge.KNOWLEDGE_TOOLS or operation == "call" or operation in (
        "assignments.create", "assignments.complete", "assignments.correct", "assignments.problem"
    )
    with project_lock(root) if lock else nullcontext():
        project = packages.load_project(root)
        if operation in {"open", "brief"}:
            return _open(project, session_id, operation, args)
        if operation == "call":
            return services.operation_call(project, session_id, **args)
        if operation == "state":
            return services.state_read(project, args["instance"])
        if operation in services.SERVICES_TOOLS:
            return services.assignment(project, session_id, operation, args)
        return knowledge.knowledge_locked(project, session_id, operation, args)


def dispatch(root: Path, session_id: str, operation: str, arguments: dict) -> dict:
    """Return a structured result. Only the transport that wrote it may acknowledge delivery."""
    try:
        try:
            path = Path(root).resolve(strict=True)
        except (OSError, RuntimeError, TypeError, ValueError) as exc:
            raise EngineError("invalid_path", "Cannot resolve the project directory.") from exc
        data = _run(path, session_id, operation, arguments)
        return {"ok": True, **data}
    except EngineError as exc:
        return {"ok": False, "error": exc.as_dict()}
    except OSError as exc:
        return {"ok": False, "error": EngineError(
            "file_error", "A project file could not be accessed.", errno=exc.errno
        ).as_dict()}
