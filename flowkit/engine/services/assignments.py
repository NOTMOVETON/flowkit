"""Persist skill assignments and enforce the immediate caller/executor boundary."""

from uuid import uuid4

from .. import context
from ..model import EngineError, Project
from ..validation import validate
from .attachments import capture, read_attachment
from .store import (
    check_request,
    deserialize,
    digest,
    replay,
    save_receipt,
    serialize,
    transaction,
    validate_session,
)


_STRING = {"type": "string", "pattern": r"\S"}
_REVISION = {"type": "integer", "minimum": 0}
_MAPPING = {"type": "object"}
_PROBLEM = {
    "type": "object",
    "required": ["field", "expected", "actual", "request"],
    "additionalProperties": False,
    "properties": {name: _STRING for name in ("field", "expected", "actual", "request")},
}
_MUTATION_PROPERTIES = {"id": _STRING, "expected_revision": _REVISION, "request_id": _STRING}


def _tool(description, properties, required):
    return {
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        },
    }


SERVICES_TOOLS = {
    "assignments.create": _tool(
        "Register complete inputs for one execution of a skill, optionally delegated to a child session.",
        {
            "address": _STRING,
            "inputs": _MAPPING,
            "request_id": _STRING,
            "parent_id": _STRING,
            "child_session": _STRING,
        },
        ["address", "inputs", "request_id"],
    ),
    "assignments.get": _tool("Read an assignment by ID.", {"id": _STRING}, ["id"]),
    "assignments.resume": _tool(
        "Find assignments for this session or resume a specific assignment and its immediate children.",
        {"id": _STRING},
        [],
    ),
    "assignments.complete": _tool(
        "Submit the executor's outputs for an assignment.",
        {**_MUTATION_PROPERTIES, "outputs": _MAPPING},
        [*_MUTATION_PROPERTIES, "outputs"],
    ),
    "assignments.problem": _tool(
        "Report an input problem as the executor or request corrected output as the caller.",
        {**_MUTATION_PROPERTIES, "problem": _PROBLEM},
        [*_MUTATION_PROPERTIES, "problem"],
    ),
    "assignments.correct": _tool(
        "Provide corrected complete inputs as the caller.",
        {**_MUTATION_PROPERTIES, "inputs": _MAPPING},
        [*_MUTATION_PROPERTIES, "inputs"],
    ),
    "assignments.attachment": _tool(
        "Read part of a declared file or path input belonging to the assignment.",
        {
            "id": _STRING,
            "pointer": {"type": "string"},
            "offset": {"type": "integer", "minimum": 0},
            "limit": {"type": "integer", "minimum": 1, "maximum": 65536},
        },
        ["id", "pointer"],
    ),
}


def _record(db, assignment_id, session_id):
    row = db.execute(
        "SELECT payload, owner_session, session FROM assignments WHERE id = ?", (assignment_id,)
    ).fetchone()
    if row is None:
        raise EngineError("assignment_not_found", "Assignment does not exist.", id=assignment_id)
    if session_id not in (row["owner_session"], row["session"]):
        raise EngineError(
            "assignment_forbidden", "This session cannot access the assignment.", id=assignment_id
        )
    record = deserialize(row["payload"])
    if (record.get("id") != assignment_id or record.get("session") != row["session"]
            or record.get("owner_session") != row["owner_session"]):
        raise EngineError("storage_error", "The assignment identity is inconsistent.", id=assignment_id)
    return record


def _require_actor(record, session_id, actor):
    field = "owner_session" if actor == "owner" else "session"
    if record[field] != session_id:
        raise EngineError(
            "assignment_forbidden", f"The assignment {actor} must perform this operation.", id=record["id"]
        )


def _definition(resolved):
    instance = resolved.instance
    return digest({
        "address": resolved.address,
        "instance": instance.address,
        "chain": [
            {
                "instance": mount.address,
                "package": mount.package.ref,
                "digest": mount.package.digest,
                "config": mount.config,
                # Sibling instances and child spaces have independent releases.
                "space": {k: v for k, v in mount.space.items() if k not in ("instances", "spaces")},
            }
            for mount in resolved.chain
        ],
        "path": resolved.path,
        "edge": resolved.edge,
        "skill": resolved.skill,
        "inputs": resolved.input_schema,
        "outputs": resolved.output_schema,
        "required_inputs": resolved.required_inputs,
    })


def _pinned(project, record):
    try:
        resolved = context.resolve(project, record["address"])
    except EngineError as exc:
        raise EngineError(
            "assignment_changed", "The saved skill selection cannot be resolved.", id=record["id"]
        ) from exc
    if _definition(resolved) != record["definition"]:
        raise EngineError("assignment_changed", "The saved skill selection has changed.", id=record["id"])
    return resolved


def _public(record):
    return {name: value for name, value in record.items() if name != "definition"}


def _summary(record, *, include_results=False):
    names = (
        "id", "address", "instance", "parent_id", "owner_session", "session", "delegated", "status", "revision"
    )
    if include_results:
        names += ("outputs", "problem")
    return {name: record[name] for name in names if name in record}


def _replayed(db, session_id, request_id, fingerprint):
    prior = replay(db, "assignments:" + session_id, request_id, fingerprint)
    if prior is not None:
        original_call, result = prior
        return {**result, "mutation": {"status": "replayed", "original_call": original_call}}
    return None


def _receipt(db, session_id, request_id, fingerprint, record):
    result = {**_public(record), "mutation": {"status": "saved"}}
    save_receipt(db, "assignments:" + session_id, request_id, fingerprint, result)
    return result


def _create(db, project, session_id, args):
    executor = args.get("child_session", session_id)
    validate_session(executor)
    parent_id = args.get("parent_id")
    if parent_id is not None:
        parent = _record(db, parent_id, session_id)
        _require_actor(parent, session_id, "executor")

    fingerprint = digest({
        "operation": "assignments.create", "address": args["address"], "inputs": args["inputs"],
        "session": executor, "parent_id": parent_id,
    })
    prior = _replayed(db, session_id, args["request_id"], fingerprint)
    if prior is not None:
        return prior

    if parent_id is not None:
        _pinned(project, parent)
    resolved = context.resolve(project, args["address"])
    context.validate_inputs(resolved, args["inputs"])
    instance = resolved.instance
    record = {
        "id": uuid4().hex,
        "address": resolved.address,
        "instance": instance.address,
        "package": instance.package.ref,
        "definition": _definition(resolved),
        "owner_session": session_id,
        "session": executor,
        "parent_id": parent_id,
        "delegated": executor != session_id,
        "inputs": args["inputs"],
        "status": "open",
        "revision": 1,
    }
    db.execute(
        "INSERT INTO assignments (id, owner_session, session, parent_id, payload) VALUES (?, ?, ?, ?, ?)",
        (record["id"], session_id, executor, parent_id, serialize(record)),
    )
    attachments = capture(db, project.root, record["id"], resolved.input_schema, record["inputs"])
    if attachments:
        record["attachments"] = attachments
        _save(db, record)
    return _receipt(db, session_id, args["request_id"], fingerprint, record)


def _save(db, record):
    db.execute("UPDATE assignments SET payload = ? WHERE id = ?", (serialize(record), record["id"]))


def _mutate(db, project, session_id, operation, args, record):
    # Check potential actors before replay. A prior receipt cannot disclose another session's result.
    if operation == "assignments.complete":
        _require_actor(record, session_id, "executor")
    elif operation == "assignments.correct":
        _require_actor(record, session_id, "owner")

    fingerprint = digest({"operation": operation, **args})
    prior = _replayed(db, session_id, args["request_id"], fingerprint)
    if prior is not None:
        return prior

    if args["expected_revision"] != record["revision"]:
        raise EngineError(
            "stale_revision", "The assignment revision has changed.",
            id=record["id"], expected_revision=args["expected_revision"], actual_revision=record["revision"],
        )
    resolved = _pinned(project, record)
    status = record["status"]
    if operation == "assignments.complete" and status in ("open", "needs_output"):
        context.validate_outputs(resolved, args["outputs"])
        record.update(outputs=args["outputs"], status="completed")
        record.pop("problem", None)
    elif operation == "assignments.correct" and status == "needs_input":
        context.validate_inputs(resolved, args["inputs"])
        attachments = capture(db, project.root, record["id"], resolved.input_schema, args["inputs"])
        record.pop("attachments", None)
        if attachments:
            record["attachments"] = attachments
        record.update(inputs=args["inputs"], status="open")
        record.pop("problem", None)
    elif operation == "assignments.problem" and status == "open":
        _require_actor(record, session_id, "executor")
        record.update(problem=args["problem"], status="needs_input")
    elif operation == "assignments.problem" and status == "completed":
        _require_actor(record, session_id, "owner")
        record.update(problem=args["problem"], status="needs_output")
        record.pop("outputs", None)
    else:
        raise EngineError(
            "invalid_transition", "The assignment status does not permit this operation.",
            id=record["id"], status=status, operation=operation,
        )

    record["revision"] += 1
    _save(db, record)
    return _receipt(db, session_id, args["request_id"], fingerprint, record)


def _resume(db, session_id, record):
    if record is None:
        rows = db.execute(
            "SELECT payload FROM assignments WHERE owner_session = ? OR session = ? ORDER BY rowid",
            (session_id, session_id),
        )
        return {"assignments": [_summary(deserialize(row["payload"])) for row in rows]}
    result = _public(record)
    if session_id == record["session"]:
        rows = db.execute("SELECT payload FROM assignments WHERE parent_id = ? ORDER BY rowid", (record["id"],))
        result["children"] = [_summary(deserialize(row["payload"]), include_results=True) for row in rows]
    return result


def assignment(project: Project, session_id: str, operation: str, args: dict) -> dict:
    """Apply one verified assignment request in a consistent transaction."""
    validate_session(session_id)
    tool = SERVICES_TOOLS.get(operation)
    if tool is None:
        raise EngineError("unknown_operation", "Unknown assignment operation.", operation=operation)
    validate(tool["inputSchema"], args, label="arguments")
    write = operation in (
        "assignments.create", "assignments.complete", "assignments.correct", "assignments.problem"
    )
    if write:
        check_request(args["request_id"], args.get("expected_revision"))
    with transaction(project.root, write=write) as db:
        if operation == "assignments.create":
            return _create(db, project, session_id, args)
        record = _record(db, args["id"], session_id) if "id" in args else None
        if operation == "assignments.resume":
            return _resume(db, session_id, record)
        if operation == "assignments.get":
            return _public(record)
        if operation == "assignments.attachment":
            return read_attachment(
                db, project.root, record["id"], args["pointer"], args.get("offset", 0), args.get("limit", 8192)
            )
        return _mutate(db, project, session_id, operation, args, record)


def assignment_for_open(project: Project, session_id: str, assignment_id: str) -> dict:
    """Return the executor's current bound assignment for instruction delivery."""
    validate_session(session_id)
    with transaction(project.root, write=False) as db:
        record = _record(db, assignment_id, session_id)
        _require_actor(record, session_id, "executor")
        _pinned(project, record)
        return _public(record)
