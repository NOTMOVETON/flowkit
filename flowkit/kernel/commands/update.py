"""Ask the owner about the exact program update prepared by the command line."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable

from ..errors import KernelError
from .base import Command, arguments, flag, text
from .consent import ask

if TYPE_CHECKING:
    from ..api import Kernel

Prepare = Callable[[dict[str, Any]], tuple[dict[str, Any], Callable[[], None]]]


def _update(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    if args.get("latest") and "to" in args:
        raise KernelError("invalid_request", "Choose either --latest or --to REF.")
    if kernel.prepare_update is None:
        raise KernelError("update_failed", "Run flowkit update from the installed command line.")
    plan, apply = kernel.prepare_update(args)
    if args.get("check"):
        return {"status": "checked", **plan}
    ask(kernel, "Replace the installed FlowKit program", plan)
    apply()
    return {"status": "updated", **plan}


COMMANDS = (
    Command("update", "Check or replace the installed FlowKit program at one Git revision.",
            arguments({"source": text("Trusted local FlowKit clone. Defaults to the recorded local source."),
                       "to": text("Local Git revision, such as a tag or commit. Defaults to HEAD."),
                       "latest": flag("Get HEAD from the official repository over the network instead."),
                       "check": flag("Show the plan without installing anything."),
                       "plugins": {"enum": ["none", "codex", "claude", "both"],
                                   **text("Update installed plugins from the local clone: none (default), codex, "
                                          "claude or both.")}}),
            _update, "human", "optional"),
)
