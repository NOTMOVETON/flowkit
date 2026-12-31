"""Commands that give an agent the texts it works by."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..context.providers import Opened
from ..context.render import brief_context, open_context
from ..context.sources import working_folder
from ..sessions.delivery import Delivery
from ..sessions.store import session_key
from .base import Command, arguments, flag, text
from .work import open_assignment

if TYPE_CHECKING:
    from ..api import Kernel

_LIMIT = {"type": "integer", "minimum": 1,
          "description": "Refuse an answer above this many bytes instead of cutting it."}
_FROM = text("Address of the instance the skill is called from; needed for ext:<extension>.<skill>.")


def _open(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    key = session_key(session)
    delivery = Delivery(kernel.database)
    cwd = working_folder(args["cwd"]) if "cwd" in args else None
    received = {} if args.get("full") else delivery.received(key)
    if "assignment" in args:
        answer = open_assignment(kernel, key, args, cwd=cwd, received=received)
    else:
        answer = open_context(
            kernel, kernel.project(), key, args.get("address"), inputs=args.get("inputs"), caller=args.get("from"),
            work=args.get("work"), cwd=cwd, received=received, limit_bytes=args.get("limit_bytes"))
    for observer in kernel.open_observers:
        observer(kernel, key, answer.opened or Opened())
    token = delivery.prepare(key, answer.delivered)
    return {"text": answer.text, **({"token": token} if token else {})}


def _brief(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    answer = brief_context(kernel, kernel.project(), session_key(session), args["address"], caller=args.get("from"),
                           limit_bytes=args.get("limit_bytes"))
    return {"text": answer.text}


def _reset(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    Delivery(kernel.database).reset(session)
    return {"reset": True}


def _ack(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    return {"acknowledged": Delivery(kernel.database).acknowledge(session, args["token"])}


COMMANDS: list[Command] = [
    Command("open", "Enter the project, an instance or a skill and get the texts to work by.",
            arguments({
                "address": text("<instance>, <instance>.<skill> or ext:<extension>.<skill>; without it the project."),
                "inputs": {"type": "object", "description": "The brief of the skill; see its input contract."},
                "from": _FROM,
                "work": text("Name of the work in the instance that the skill is opened for."),
                "assignment": text("Id of an assignment to execute, instead of an address, inputs, from and work."),
                "cwd": text("Absolute working directory of the session. Repository rules that the agent environment "
                            "reads there by itself are left out."),
                "full": flag("Repeat texts this session already has."),
                "limit_bytes": _LIMIT,
            }), _open, positional=("address",)),
    Command("brief", "Show how to call a skill or an operation: description and contracts.",
            arguments({"address": text("<instance>.<skill> or ext:<extension>.<skill>."), "from": _FROM,
                       "limit_bytes": _LIMIT}, ["address"]), _brief, positional=("address",)),
    Command("reset", "Forget which texts this session has, after its history was lost.", arguments({}), _reset),
    Command("ack", "Confirm that an answer of open arrived. Wrappers call it after delivering the text.",
            arguments({"token": text("Token returned with the answer.")}, ["token"]), _ack, positional=("token",)),
]
