"""Tasks that one session hands to another, with their results and corrections.

The session that creates an assignment owns it, the session it names executes it; both may be
the same. An assignment made for delegation names nobody: the first other session that opens it
by its id claims it. The id is random and known only to its owner, so it is the permission to do
that.

An assignment fixes what was asked: when the skill, its route or its instance change afterwards,
it can still be read but no longer carried out.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict
from functools import cached_property
import json
from pathlib import Path
import sqlite3
from typing import TYPE_CHECKING, Any, Iterator, Literal, Mapping, NamedTuple
from uuid import uuid4

from ..context.document import Context, Document, fenced_value
from ..context.parts import Owner
from ..context.render import compose_delegated, open_context, resolve_inputs
from ..context.routing import Extensions, ResolvedSkill, Router
from ..context.works import require_work
from ..errors import KernelError
from ..fields import local_name
from ..io.store import Area, session_key
from ..project.tree import Project
from ..schema import json_text, validate
from ..storage.api import StorageService
from .attachments import ATTACHMENTS, DEFAULT_CHUNK, capture, read_attachment
from .receipts import RECEIPTS, check_request_id, fingerprint, replayed, save_receipt

if TYPE_CHECKING:
    from ..api import Kernel

ASSIGNMENTS = Area("assignments", ((
    """CREATE TABLE assignments (
        id TEXT PRIMARY KEY, owner_session TEXT NOT NULL, session TEXT NOT NULL,
        parent_id TEXT REFERENCES assignments(id), definition TEXT NOT NULL, record TEXT NOT NULL)""",
    "CREATE INDEX assignment_owner ON assignments(owner_session)",
    "CREATE INDEX assignment_executor ON assignments(session)",
    "CREATE INDEX assignment_parent ON assignments(parent_id)",
),))
_AREAS = (ASSIGNMENTS, ATTACHMENTS, RECEIPTS)
_SUMMARY = ("id", "address", "work", "parent_id", "owner_session", "session", "delegated", "claimed", "status",
            "revision")
# Stands in the column ``session`` until somebody claims the assignment. No session has an empty key.
_NOBODY = ""
_NEXT_STEP = {
    "open": "Send the result with `assignments.complete`. If the brief cannot be carried out, say why with "
            "`assignments.problem`.",
    "needs_input": "Wait until the caller corrects the inputs.",
    "needs_output": "The caller asks to correct the result. Send it again with `assignments.complete`.",
    "completed": "The result was sent. Nothing is left to do unless the caller asks for a correction.",
}


class _Saved(NamedTuple):
    record: dict[str, Any]
    definition: str


def _owner_identity(owner: Owner) -> dict[str, Any]:
    # A working folder has no digest: its texts may change at any time, its contracts are compared below.
    config = asdict(owner.instance.config) if owner.instance else None
    if config is not None:
        # Keep the same definition for existing assignments after adding user rule switches.
        for rules in config["skills"].values():
            rules["enabled"] = rules.pop("switch") is not False
    return {"address": owner.address, "extension": owner.extension.ref, "digest": owner.extension.digest,
            "config": config}


def _step_identity(step: ResolvedSkill) -> dict[str, Any]:
    return {
        "skill": step.name, "declaration": step.declaration, "owner": _owner_identity(step.owner),
        "caller": _owner_identity(Owner(step.caller.extension, step.caller)) if step.caller else None,
        "routes": [{"caller": _owner_identity(route.caller), "alias": route.alias, "spec": route.spec}
                   for route in step.routes],
        "inputs": [step.inputs.schema, step.inputs.system, step.inputs.settings], "outputs": step.outputs.schema,
    }


class Assignments:
    """The assignments of a project as one session may see and change them."""

    def __init__(self, kernel: Kernel, session: str | None) -> None:
        self._kernel = kernel
        self._session = session_key(session)

    @property
    def _root(self) -> Path:
        return self._kernel.root

    @cached_property
    def _project(self) -> Project:
        return self._kernel.project()

    @cached_property
    def _storage(self) -> StorageService:
        return self._kernel.open_storage(self._project)

    def create(self, address: str, inputs: dict[str, Any], request_id: str, *, caller: str | None = None,
               parent_id: str | None = None, child_session: str | None = None, delegate: bool = False,
               work: str | None = None, instructions: str | None = None) -> dict[str, Any]:
        """Register one execution of a skill for this session, for ``child_session``, or with ``delegate`` for
        the first other session that opens it.

        ``caller`` is the instance the skill is called from. A route in ``address`` that leaves an
        instance has that instance as its caller.
        """
        check_request_id(request_id)
        if delegate and child_session is not None:
            raise KernelError("invalid_request", "Give either delegate or child_session. With delegate the executor is "
                              "the session that opens the assignment.")
        executor = None if delegate else session_key(self._session if child_session is None else child_session)
        if work is not None:
            local_name(work, "work")
        options = {"from": caller, "work": work, "instructions": instructions}
        given = {name: value for name, value in options.items() if value is not None}
        effect = fingerprint({"operation": "create", "address": address, "inputs": inputs, "session": executor,
                              "parent_id": parent_id, **given})
        with self._kernel.database.transaction(*_AREAS) as db:
            parent = None if parent_id is None else self._load(db, parent_id, actor="executor")
            prior = self._replayed(db, request_id, effect)
            if prior is not None:
                return prior
            if parent is not None:
                self._pinned(parent)
            target, definition = self._resolve(address, caller)
            if work is not None:
                if target.instance is None:
                    raise KernelError("invalid_request", "A single call without an instance has no works.",
                                      address=address)
                require_work(self._kernel.open_state(self._storage), target.instance, work)
            resolve_inputs(self._storage, target, inputs, mode="agent")
            record = {
                "id": uuid4().hex, "address": address,
                "instance": target.instance.address if target.instance else None,
                "extension": target.owner.extension.ref, **given,
                "owner_session": self._session, "session": executor, "parent_id": parent_id,
                "delegated": executor != self._session, **({"claimed": False} if delegate else {}),
                "inputs": inputs, "status": "open", "revision": 1,
            }
            self._attach(db, record, target)
            db.execute("""INSERT INTO assignments (id, owner_session, session, parent_id, definition, record)
                          VALUES (?, ?, ?, ?, ?, ?)""",
                       (record["id"], self._session, executor or _NOBODY, parent_id, definition, json_text(record)))
            save_receipt(db, self._namespace, request_id, effect, record)
        return record

    def get(self, assignment_id: str) -> dict[str, Any]:
        """Return an assignment to its owner or executor."""
        with self._kernel.database.transaction(*_AREAS, write=False) as db:
            return self._load(db, assignment_id).record

    def listed(self) -> list[dict[str, Any]]:
        """List the assignments this session owns or executes, oldest first."""
        with self._kernel.database.transaction(*_AREAS, write=False) as db:
            rows = db.execute("SELECT record FROM assignments WHERE owner_session = ? OR session = ? ORDER BY rowid",
                              (self._session, self._session)).fetchall()
        return [_only(json.loads(row["record"]), _SUMMARY) for row in rows]

    def resume(self, assignment_id: str) -> dict[str, Any]:
        """Return an assignment; its executor also gets the immediate children with their results."""
        with self._kernel.database.transaction(*_AREAS, write=False) as db:
            record = self._load(db, assignment_id).record
            if record["session"] != self._session:
                return record
            rows = db.execute("SELECT record FROM assignments WHERE parent_id = ? ORDER BY rowid",
                              (assignment_id,)).fetchall()
        children = [_only(json.loads(row["record"]), (*_SUMMARY, "outputs", "problem")) for row in rows]
        return {**record, "children": children}

    def complete(self, assignment_id: str, outputs: dict[str, Any], request_id: str) -> dict[str, Any]:
        """Send the result as the executor."""
        return self._change("complete", assignment_id, "outputs", outputs, request_id)

    def problem(self, assignment_id: str, problem: dict[str, str], request_id: str) -> dict[str, Any]:
        """Report unusable inputs as the executor, or an unusable result as the owner."""
        return self._change("problem", assignment_id, "problem", problem, request_id)

    def correct(self, assignment_id: str, inputs: dict[str, Any], request_id: str) -> dict[str, Any]:
        """Replace the inputs as the owner."""
        return self._change("correct", assignment_id, "inputs", inputs, request_id)

    def attachment(self, assignment_id: str, pointer: str, offset: int = 0,
                   limit: int = DEFAULT_CHUNK) -> dict[str, Any]:
        """Read a part of a file handed over with the inputs."""
        with self._kernel.database.transaction(*_AREAS, write=False) as db:
            self._load(db, assignment_id)
            return read_attachment(db, self._root, assignment_id, pointer, offset, limit)

    def open(self, assignment_id: str, *, received: Mapping[str, str], cwd: Path | None = None,
             limit_bytes: int | None = None) -> Context:
        """Give the executor the texts to work by.

        In the session of the owner it continues what the session already ``received``; another
        session gets a delegated answer that stands on its own. An assignment without an executor stays
        without one until :meth:`claiming`.
        """
        with self._kernel.database.transaction(*_AREAS, write=False) as db:
            saved = self._load(db, assignment_id, actor="claimant")
        self._pinned(saved)
        record = saved.record
        fixed = {"inputs": record["inputs"], "instructions": record.get("instructions"), "caller": record.get("from"),
                 "work": record.get("work"), "cwd": cwd, "limit_bytes": limit_bytes}
        if record["delegated"]:
            answer = compose_delegated(self._kernel, self._project, self._session, record["address"],
                                       received=received, **fixed)
        else:
            answer = open_context(self._kernel, self._project, self._session, record["address"], mode="agent",
                                  received=received, **fixed)
        document = Document({}, limit_bytes)
        for item in answer.fragments:
            document.add(item.source, item.text, slot=item.slot, shown=item.shown, stands_for=item.stands_for,
                         results=item.results, origin=item.origin)
        document.add("assignment", _progress(record))
        return Context(document.finish().fragments, answer.opened)

    @contextmanager
    def claiming(self, assignment_id: str) -> Iterator[None]:
        """Make this session the executor if there is none, before the block gives its answer out.

        When the block fails, nobody has seen the answer, and the assignment is free again.
        """
        with self._kernel.database.transaction(*_AREAS) as db:
            before = self._load(db, assignment_id, actor="claimant").record
            free = before["session"] is None
            if free:
                self._assign(db, {**before, "session": self._session, "claimed": True})
        try:
            yield
        except BaseException:
            if free:
                with self._kernel.database.transaction(*_AREAS) as db:
                    self._assign(db, before)
            raise

    @staticmethod
    def _assign(db: sqlite3.Connection, record: dict[str, Any]) -> None:
        db.execute("UPDATE assignments SET session = ?, record = ? WHERE id = ?",
                   (record["session"] or _NOBODY, json_text(record), record["id"]))

    @property
    def _namespace(self) -> str:
        return f"assignments:{self._session}"

    def _replayed(self, db: sqlite3.Connection, request_id: str, effect: str) -> dict[str, Any] | None:
        return replayed(db, self._namespace, request_id, effect)

    def _load(self, db: sqlite3.Connection, assignment_id: str, *,
              actor: Literal["owner", "executor", "claimant"] | None = None) -> _Saved:
        """Read an assignment for a session that has a part in it. A ``claimant`` executes it or may become
        its executor."""
        row = db.execute("SELECT owner_session, session, definition, record FROM assignments WHERE id = ?",
                         (assignment_id,)).fetchone()
        if row is None:
            raise KernelError("assignment_not_found", "No assignment has this id.", id=assignment_id)
        saved = _Saved(json.loads(row["record"]), row["definition"])
        if self._session not in (row["owner_session"], row["session"]):
            self._check_claim(saved.record, actor)
        elif actor is not None:
            self._require(saved.record, "owner" if actor == "owner" else "executor")
        return saved

    def _check_claim(self, record: dict[str, Any], actor: str | None) -> None:
        """Let a session without a part in the assignment only claim one that is free."""
        identifier, claimed = record["id"], record.get("claimed")
        if claimed:
            raise KernelError("assignment_claimed", "Another session has opened this assignment and executes it; its "
                              f"status is {record['status']}. An assignment has one executor. Its owner can create "
                              "another one.", id=identifier, status=record["status"])
        if claimed is None:
            raise KernelError("assignment_forbidden", "The assignment belongs to other sessions.", id=identifier)
        if actor != "claimant":
            raise KernelError("assignment_unclaimed", "Nobody executes this assignment yet. Open it first: `open "
                              f"--assignment {identifier}` makes this session its executor.", id=identifier)

    def _require(self, record: dict[str, Any], actor: Literal["owner", "executor"]) -> None:
        if actor == "executor" and record["session"] is None:
            raise KernelError("assignment_unclaimed", "Nobody has opened this assignment yet, and the session that "
                              "created it cannot execute it. Give the id to a subagent; it opens the assignment with a "
                              "session key of its own.", id=record["id"])
        if record["owner_session" if actor == "owner" else "session"] != self._session:
            raise KernelError("assignment_forbidden", f"Only the {actor} of the assignment can do this.",
                              id=record["id"], actor=actor)

    def _resolve(self, address: str, caller: str | None) -> tuple[ResolvedSkill, str]:
        """Resolve an address and fingerprint everything on the way that shapes the task."""
        project = self._project
        router = Router(project, Extensions(project, self._kernel.store, self._kernel.approvals, self._kernel.user.config))
        origin = project.instance(caller) if caller else None
        target = router.resolve(address, origin)
        owner, path = router.locate(address, origin)
        names = path.split(".")
        passed = [router.resolve(".".join((owner.address, *names[:count])), origin)
                  for count in range(1, len(names))]
        return target, fingerprint([_step_identity(step) for step in (*passed, target)])

    def _pinned(self, saved: _Saved) -> ResolvedSkill:
        """Resolve the skill of an assignment and make sure it is still the one that was chosen."""
        record = saved.record
        try:
            target, definition = self._resolve(record["address"], record.get("from"))
        except KernelError as exc:
            raise KernelError("assignment_changed", f"The skill of the assignment is not available any more: "
                              f"{exc.message}", id=record["id"], reason=exc.as_dict()) from exc
        if definition != saved.definition:
            raise KernelError("assignment_changed", "The skill, its route or the rules of its instance changed after "
                              "the assignment was created. Create a new one.", id=record["id"])
        return target

    def _attach(self, db: sqlite3.Connection, record: dict[str, Any], target: ResolvedSkill) -> None:
        attachments = capture(db, self._root, record["id"], target.inputs.caller_schema, record["inputs"])
        record.pop("attachments", None)
        if attachments:
            record["attachments"] = attachments

    def _change(self, operation: Literal["complete", "problem", "correct"], assignment_id: str, field: str,
                value: dict[str, Any], request_id: str) -> dict[str, Any]:
        check_request_id(request_id)
        effect = fingerprint({"operation": operation, "id": assignment_id, field: value})
        actor = {"complete": "executor", "correct": "owner"}.get(operation)
        with self._kernel.database.transaction(*_AREAS) as db:
            saved = self._load(db, assignment_id, actor=actor)  # type: ignore[arg-type]
            prior = self._replayed(db, request_id, effect)
            if prior is not None:
                return prior
            target, record = self._pinned(saved), saved.record
            status = record["status"]
            if operation == "complete" and status in ("open", "needs_output"):
                validate(target.outputs.schema, value, label=f"{target.address} outputs")
                record.pop("problem", None)
                record.update(outputs=value, status="completed")
            elif operation == "correct" and status == "needs_input":
                resolve_inputs(self._storage, target, value, mode="agent")
                record.pop("problem", None)
                record.update(inputs=value, status="open")
                self._attach(db, record, target)
            elif operation == "problem" and status == "open":
                self._require(record, "executor")
                record.update(problem=value, status="needs_input")
            elif operation == "problem" and status == "completed":
                self._require(record, "owner")
                del record["outputs"]
                record.update(problem=value, status="needs_output")
            else:
                raise KernelError("invalid_transition", f"The assignment is {status}; {operation} is not possible now.",
                                  id=assignment_id, status=status, operation=operation)
            record["revision"] += 1
            db.execute("UPDATE assignments SET record = ? WHERE id = ?", (json_text(record), assignment_id))
            save_receipt(db, self._namespace, request_id, effect, record)
        return record


def _only(record: dict[str, Any], names: tuple[str, ...]) -> dict[str, Any]:
    return {name: record[name] for name in names if name in record}


def _progress(record: dict[str, Any]) -> str:
    """Tell the executor where the assignment stands and what to do with the result."""
    shown = _only(record, ("id", "status", "problem", "attachments"))
    lines = ["## Assignment", fenced_value(shown), _NEXT_STEP[record["status"]]]
    if "attachments" in record:
        lines.append("Read an attached file with `assignments.attachment`, its id and pointer.")
    return "\n\n".join(lines)
