"""Commands that run operations, hand work to other agents and take back the results."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping

from ..context.document import Context
from ..errors import KernelError
from ..operations.call import call_operation
from ..sessions.assignments import Assignments
from ..sessions.attachments import DEFAULT_CHUNK, MAX_CHUNK
from .base import Command, arguments, flag, text
from .limits import cut, paging

if TYPE_CHECKING:
    from ..api import Kernel

_ID = text("Id of the assignment.")
_REQUEST = text("Your own key of this request. Repeat it with the same arguments when an answer was lost.")
_INPUTS = {"type": "object", "description": "The brief of the skill; see its input contract."}
_PROBLEM = {
    "type": "object", "additionalProperties": False, "required": ["field", "expected", "actual", "request"],
    "description": "What is wrong: field, expected, actual, and request, which says what to change.",
    "properties": {
        "field": text("The field in question, for example inputs.scope."), "expected": text("What was expected."),
        "actual": text("What was found."), "request": text("What the other side should do."),
    },
}


def assignments(kernel: Kernel, session: str | None) -> Assignments:
    """Give access to the assignments of an approved project."""
    kernel.require_approved()
    return Assignments(kernel, session)


def open_assignment(kernel: Kernel, session: str, args: dict[str, Any], *, cwd: Path | None,
                    received: Mapping[str, str]) -> Context:
    """Answer ``open`` when it names an assignment instead of an address."""
    fixed = sorted(args.keys() & {"address", "inputs", "from", "work"})
    if fixed:
        raise KernelError("invalid_request", f"The assignment already fixes {', '.join(fixed)}.", arguments=fixed)
    return assignments(kernel, session).open(args["assignment"], received=received, cwd=cwd,
                                             limit_bytes=args.get("limit_bytes"))


def _call(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    return call_operation(kernel, session, args["address"], args["operation"], args.get("inputs", {}),
                          args["request_id"], caller=args.get("from"))


def _create(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    return assignments(kernel, session).create(
        args["address"], args["inputs"], args["request_id"], caller=args.get("from"), parent_id=args.get("parent_id"),
        child_session=args.get("child_session"), delegate=args.get("delegate", False), work=args.get("work"),
        instructions=args.get("instructions"))


def _get(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    return assignments(kernel, session).get(args["id"])


def _resume(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    found = assignments(kernel, session)
    return found.resume(args["id"]) if "id" in args else cut(
        "assignments", found.listed(), args)


def _complete(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    return assignments(kernel, session).complete(args["id"], args["outputs"], args["request_id"])


def _problem(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    return assignments(kernel, session).problem(args["id"], args["problem"], args["request_id"])


def _correct(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    return assignments(kernel, session).correct(args["id"], args["inputs"], args["request_id"])


def _attachment(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    return assignments(kernel, session).attachment(
        args["id"], args["pointer"], args.get("offset", 0), args.get("limit", DEFAULT_CHUNK))


COMMANDS: tuple[Command, ...] = (
    Command("call", "Run an operation of an extension. It may change the state of its instance.",
            arguments({
                "address": text("Address of the instance, or ext:<extension> for a single call without one."),
                "operation": text("Name of the operation."),
                "inputs": {"type": "object", "description": "Inputs of the operation; brief shows the contract."},
                "request_id": _REQUEST,
                "from": text("Address of the instance the operation is called from, if any."),
            }, ["address", "operation", "request_id"]), _call, positional=("address", "operation", "inputs")),
    Command("assignments.create", "Hand a skill with complete inputs to another session, or register it for this one.",
            arguments({
                "address": text("<instance>.<skill>, a route behind it, or ext:<extension>.<skill>."),
                "inputs": _INPUTS,
                "request_id": _REQUEST,
                "from": text("Address of the instance the skill is called from, if any; "
                             "a route that leaves an instance has that instance as its caller."),
                "parent_id": text("Id of the assignment this session executes and needs the result for."),
                "delegate": flag("For a subagent: the first other session that opens the assignment by its id becomes "
                                 "its executor. Without this and child_session the assignment is for this session."),
                "child_session": text("Session key of the executor, instead of delegate, when it is known already."),
                "work": text("Name of the work in the instance of the skill."),
                "instructions": text("Instructions for this assignment only. They have the highest priority."),
            }, ["address", "inputs", "request_id"]), _create, positional=("address",)),
    Command("assignments.get", "Show an assignment that this session owns or executes.",
            arguments({"id": _ID}, ["id"]), _get, positional=("id",)),
    Command("assignments.resume", "List the assignments of this session, or show one with the results of its children.",
            arguments({"id": _ID, **paging(of="assignments")}), _resume, positional=("id",)),
    Command("assignments.complete", "Send the result of an assignment as its executor.",
            arguments({"id": _ID, "outputs": {"type": "object", "description": "The result; see the output contract."},
                       "request_id": _REQUEST}, ["id", "outputs", "request_id"]), _complete, positional=("id",)),
    Command("assignments.problem", "Ask the owner to correct the inputs, or the executor to correct the result.",
            arguments({"id": _ID, "problem": _PROBLEM, "request_id": _REQUEST}, ["id", "problem", "request_id"]),
            _problem, positional=("id",)),
    Command("assignments.correct", "Replace the inputs after the executor reported a problem with them.",
            arguments({"id": _ID, "inputs": _INPUTS, "request_id": _REQUEST}, ["id", "inputs", "request_id"]),
            _correct, positional=("id",)),
    Command("assignments.attachment", "Read a part of a file that was handed over with the inputs.",
            arguments({
                "id": _ID,
                "pointer": {"type": "string", "description": "Pointer of the file in the inputs, for example /scope."},
                "offset": {"type": "integer", "minimum": 0, "description": "First character; 0 by default."},
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_CHUNK,
                          "description": f"Number of characters; {DEFAULT_CHUNK} by default."},
            }, ["id", "pointer"]), _attachment, positional=("id", "pointer")),
)
