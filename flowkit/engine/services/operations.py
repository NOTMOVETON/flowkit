"""Trusted extension operations and their transactional state receipts."""

from __future__ import annotations

from ..model import EngineError, Instance, Project
from ..packages import handler_path, require_trust, schema_for
from ..validation import validate
from .handler import run_handler
from .store import (check_request, deserialize, digest, replay, save_receipt,
                    serialize, transaction, validate_session)

_RESERVED = {"ok", "mutation", "revision"}


def _instance(project: Project, address: str) -> Instance:
    instance = project.instances.get(address)
    if instance is None:
        raise EngineError("unknown_instance", f"Unknown instance: {address}", instance=address)
    return instance


def _package_id(instance: Instance) -> str:
    return instance.package.ref.rsplit("@", 1)[0]


def _snapshot(db, instance: Instance) -> tuple[int, dict]:
    row = db.execute("SELECT package_id, revision, payload FROM states WHERE instance = ?",
                     (instance.address,)).fetchone()
    if row is None:
        _validate_state(instance, {})
        return 0, {}
    if row["package_id"] != _package_id(instance):
        raise EngineError("state_migration_required", "State belongs to a different extension",
                          instance=instance.address, package=row["package_id"])
    state = deserialize(row["payload"])
    try:
        _validate_state(instance, state)
    except EngineError as exc:
        if exc.code != "schema_validation":
            raise
        raise EngineError(
            "state_migration_required", "Stored state is incompatible with the selected release.",
            instance=instance.address, package=instance.package.ref, **exc.details,
        ) from exc
    return row["revision"], state


def _validate_state(instance: Instance, state: dict) -> None:
    declaration = instance.package.manifest.get("state")
    if declaration is not None:
        schema, _ = schema_for(instance.package, declaration)
        validate(schema, state, label="state")


def state_read(project: Project, instance: str) -> dict:
    selected = _instance(project, instance)
    with transaction(project.root, write=False) as db:
        revision, state = _snapshot(db, selected)
        return {"revision": revision, "state": state}


def _replayed(reply: dict, original_call: str, schema: dict) -> dict:
    reply = {**reply, "mutation": {"status": "replayed", "original_call": original_call}}
    validate(schema, reply, label="output")
    return reply


def operation_call(project: Project, session_id: str, instance: str, operation: str,
                   inputs: dict, *, request_id: str, expected_revision: int) -> dict:
    """Run a proposal while the facade holds the project lock for this selection."""
    validate_session(session_id)
    check_request(request_id, expected_revision)
    if expected_revision is None:
        raise EngineError("invalid_revision", "An expected revision is required")
    selected = _instance(project, instance)
    package = selected.package
    declaration = package.manifest.get("operations", {}).get(operation)
    if declaration is None:
        raise EngineError("unknown_operation", f"Unknown operation: {operation}",
                          instance=instance, operation=operation)

    require_trust(project.root, package)
    input_schema, _ = schema_for(package, declaration["inputs"])
    output_schema, _ = schema_for(package, declaration["outputs"])
    validate(input_schema, inputs, label="inputs")
    fingerprint = digest({"instance": instance, "release": package.ref, "digest": package.digest,
                          "operation": operation, "inputs": inputs,
                          "expected_revision": expected_revision})

    with transaction(project.root) as db:
        require_trust(project.root, package)
        prior = replay(db, "operations", request_id, fingerprint)
        if prior is not None:
            original_call, reply = prior
            return _replayed(reply, original_call, output_schema)

        revision, state = _snapshot(db, selected)
        if revision != expected_revision:
            raise EngineError("stale_revision", "The instance state revision has changed",
                              instance=instance, expected_revision=expected_revision,
                              actual_revision=revision)
        path = handler_path(package, operation)
        proposal = run_handler(path, package.root,
                               {"inputs": inputs, "state": state, "revision": revision})
        result = proposal["result"]
        if result.keys() & _RESERVED:
            raise EngineError("invalid_proposal", "Operation result contains reserved receipt fields")
        candidate = proposal.get("state", state)
        _validate_state(selected, candidate)
        changed = digest(candidate) != digest(state)
        new_revision = revision + int(changed)
        reply = {**result, "ok": True, "revision": new_revision,
                 "mutation": {"status": "saved" if changed else "unchanged"}}
        validate(output_schema, reply, label="output")
        if changed:
            db.execute(
                """INSERT INTO states(instance, package_id, revision, payload) VALUES (?, ?, ?, ?)
                   ON CONFLICT(instance) DO UPDATE SET revision=excluded.revision, payload=excluded.payload""",
                (instance, _package_id(selected), new_revision, serialize(candidate)),
            )
        original_call = save_receipt(db, "operations", request_id, fingerprint, reply)
        # A successful reply must remain deliverable after a lost response. Verify
        # the replay contract before the shared transaction commits the state.
        _replayed(reply, original_call, output_schema)
        return reply
