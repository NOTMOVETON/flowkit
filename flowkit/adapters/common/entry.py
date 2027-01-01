"""The texts a hook gives an agent when it starts."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Callable

from .agent import Agent, Services
from .bindings import Binding
from .budget import Budget
from .projects import approval_request, is_approved, session_root
from .sessions import PLUGIN_VERSION_ENV, SessionInfo, with_plugin_version

# After these events the host may have dropped texts that the session received before.
_LOST_HISTORY = frozenset({"resume", "clear", "compact"})


@dataclass(frozen=True)
class Seat:
    """One agent as its host describes it: its key and its folder.

    Unless the host fills the key into the calls itself (``fills_key``), the agent is told its key and, with
    ``worker_key``, how the keys of its subagents look.
    """

    key: str
    folder: Path
    worker_key: str = ""
    fills_key: bool = False
    session_info: SessionInfo = field(default_factory=dict)


@dataclass(frozen=True)
class Message:
    """A text for the agent. ``confirm`` is called once the host has it."""

    text: str = ""
    confirm: Callable[[], None] | None = None


def _identity(seat: Seat) -> str:
    tools = "FlowKit commands are available as tools named `flowkit_<command>`."
    if seat.fills_key:
        return (f"{tools} Use them instead of the command line: they carry the identity of this agent. "
                "`flowkit_assignments_create` with `delegate` hands work to a subagent.")
    return (f"{tools} The FlowKit session key of this agent is `{seat.key}`; every call takes it as `_session`, the "
            f"command line as `--session`. Every subagent has its own key, `{seat.worker_key}`; "
            "`flowkit_assignments_create` with `delegate` hands it work.")


def _bind(services: Services, seat: Seat, root: Path) -> None:
    info = with_plugin_version(seat.session_info, os.environ.get(PLUGIN_VERSION_ENV))
    services.bindings.save(seat.key, Binding(root, str(seat.folder), info))


def session_entry(services: Services, seat: Seat, source: str, budget: Budget) -> Message:
    """Give a starting session the entry of its project, as many whole sections as the host passes on."""
    root = session_root(services, seat.key, seat.folder)
    if root is None:
        return Message()
    if not is_approved(services.dispatch, root):
        return Message(approval_request(root))
    _bind(services, seat, root)
    agent = Agent(services.dispatch, seat.key, root)
    if source in _LOST_HISTORY:
        agent.run("reset")
    identity = f"\n{_identity(seat)}\n"
    answer = agent.answer("open", {"cwd": str(seat.folder), "budget": budget.without(identity),
                                   "budget_unit": budget.unit})
    if not answer.result["ok"]:
        return Message(f"FlowKit could not open the project {root}: {answer.result['error']['message']}\n{identity}")
    return Message(answer.result["text"] + identity, answer.confirm)


def worker_entry(services: Services, seat: Seat, parent: str) -> Message:
    """Tell a starting subagent how to use FlowKit in the project of its parent."""
    root = session_root(services, parent, seat.folder)
    if root is None or not is_approved(services.dispatch, root):
        return Message()
    _bind(services, seat, root)
    own = ("This subagent works under its own identity, separate from its parent; use the tools, not the command "
           "line." if seat.fills_key else
           f"This subagent has a FlowKit session key of its own, `{seat.key}`; every call takes it as `_session`. The "
           "key of the parent agent belongs to the parent only.")
    return Message(
        f"FlowKit serves the project {root}. Its commands are available as tools named `flowkit_<command>`. {own} "
        "An assignment given with the task is opened with `flowkit_open` and its id in `assignment`, and finished with "
        "`flowkit_assignments_complete`. A skill address given with the task is opened with `flowkit_open`.")
