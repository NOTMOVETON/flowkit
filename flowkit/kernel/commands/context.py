"""Commands that give an agent the texts it works by."""

from __future__ import annotations

from contextlib import nullcontext
from typing import TYPE_CHECKING, Any

from ..context.fitting import UNITS, fit, whole
from ..context.providers import Opened
from ..context.render import brief_context, open_context
from ..context.sources import working_folder
from ..errors import KernelError
from ..hooks.changelog import ChangeLog
from ..hooks.log import HookLog
from ..io.store import session_key
from ..sessions.delivery import Delivery
from .base import Command, arguments, flag, text
from .work import assignments, open_assignment

if TYPE_CHECKING:
    from ..api import Kernel

_LIMIT = {"type": "integer", "minimum": 1,
          "description": "Refuse an answer above this many bytes instead of cutting it."}
_BUDGET = {"type": "integer", "minimum": 1, "description": "Give as many whole sections as fit into this many "
           "characters and name the ones that were left out. A skill counts as one section."}
_UNIT = {"type": "string", "enum": list(UNITS), "description": "What budget counts: characters by default, as UTF-16 "
         "units, or UTF-8 bytes."}
_FROM = text("Address of the instance the skill is called from. A single call with ext: works without it too.")


def _open(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    if "budget" in args and "limit_bytes" in args:
        raise KernelError("invalid_request", "Give either budget or limit_bytes.")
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
    fitted = whole(answer)
    if "budget" in args:
        fitted = fit(answer, args["budget"], args.get("budget_unit", "characters"), _repeat(args))
    kernel.stop_if_cancelled()
    # Only the skill that fits in this reply can be claimed or reported to observers as opened.
    claims = "assignment" in args and fitted.given.opened is not None
    with assignments(kernel, key).claiming(args["assignment"]) if claims else nullcontext():
        for observer in kernel.open_observers:
            observer(kernel, key, fitted.given.opened or Opened())
    # Mark only the retained fragments as shown. Texts and queued results count as
    # received once the wrapper confirms delivery with ack.
    for fragment in fitted.given.fragments:
        if fragment.shown is not None:
            fragment.shown()
    token = delivery.prepare(key, fitted.given.delivered)
    results = [seq for fragment in fitted.given.fragments for seq in fragment.results]
    if results:
        token = HookLog(kernel.database).prepare(key, results, token)
    return {"text": fitted.text, "delivered": fitted.delivered, "omitted": fitted.omitted,
            **({"token": token} if token else {})}


def _repeat(args: dict[str, Any]) -> str:
    """Name the call that gives what did not fit into a budget."""
    if "assignment" in args:
        return f"`open` with the assignment `{args['assignment']}`"
    return f"`open {args['address']}`" if "address" in args else "`open`"


def _brief(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    answer = brief_context(kernel, kernel.project(), session_key(session), args["address"], caller=args.get("from"),
                           limit_bytes=args.get("limit_bytes"))
    return {"text": answer.text}


def _reset(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    Delivery(kernel.database).reset(session)
    return {"reset": True}


def _ack(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    token, key = args["token"], session_key(session)
    # One answer of ``open`` may have texts and results to confirm under the same token.
    return {"acknowledged": any([area(kernel.database).acknowledge(key, token)
                                 for area in (Delivery, HookLog, ChangeLog)])}


COMMANDS: tuple[Command, ...] = (
    Command("open", "Enter the project, an instance or a skill and get the texts to work by.",
            arguments({
                "address": text("<instance>, <instance>.<skill> or ext:<extension>.<skill>; without it the project."),
                "inputs": {"type": "object", "description": "The brief of the skill; see its input contract."},
                "from": _FROM,
                "work": text("Name of the work in the instance that the skill is opened for."),
                "assignment": text("Id of an assignment to execute, instead of an address, inputs, from and work. One "
                                   "made with delegate gets this session as its executor."),
                "cwd": text("Absolute working directory of the session. Repository rules that the agent environment "
                            "reads there by itself are left out."),
                "full": flag("Repeat texts this session already has."),
                "limit_bytes": _LIMIT,
                "budget": _BUDGET,
                "budget_unit": _UNIT,
            }), _open, positional=("address",)),
    Command("brief", "Show how to call a skill or an operation: description and contracts.",
            arguments({"address": text("<instance>.<skill> or ext:<extension>.<skill>."), "from": _FROM,
                       "limit_bytes": _LIMIT}, ["address"]), _brief, positional=("address",)),
    Command("reset", "Forget which texts this session has, after its history was lost.", arguments({}), _reset),
    Command("ack", "Confirm that an answer of open, wait or changed arrived. Wrappers call it after delivering "
            "the text.",
            arguments({"token": text("Token returned with the answer.")}, ["token"]), _ack, positional=("token",)),
)
