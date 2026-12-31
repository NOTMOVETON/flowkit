"""The texts a hook gives an agent when it starts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .agent import Agent, Services
from .bindings import Binding
from .budget import Budget, fit_sections, section_ends
from .projects import approval_request, is_approved, session_root

# After these events the host may have dropped texts that the session received before.
_LOST_HISTORY = frozenset({"resume", "clear", "compact"})
_REST = ("The rest of the project entry did not fit here. The tool `flowkit_open` without an address gives all of it "
         "(on the command line: `flowkit open`).")


@dataclass(frozen=True)
class Seat:
    """One agent as its host describes it: its key, its folder and how the keys of its subagents look."""

    key: str
    folder: Path
    worker_key: str


@dataclass(frozen=True)
class Message:
    """A text for the agent. ``confirm`` is called once the host has it."""

    text: str = ""
    confirm: Callable[[], None] | None = None


def _identity(seat: Seat) -> str:
    return (f"FlowKit commands are available as tools named `flowkit_<command>`. The FlowKit session key of this agent "
            f"is `{seat.key}`; every call takes it as `_session`, the command line as `--session`. Every subagent has "
            f"its own key, `{seat.worker_key}`, which `flowkit_assignments_create` takes as `child_session`.")


def session_entry(services: Services, seat: Seat, source: str, budget: Budget) -> Message:
    """Give a starting session the entry of its project, cut to whole sections when it is too long."""
    root = session_root(services, seat.key, seat.folder)
    if root is None:
        return Message()
    if not is_approved(services.dispatch, root):
        return Message(approval_request(root))
    services.bindings.save(seat.key, Binding(root, str(seat.folder)))
    agent = Agent(services.dispatch, seat.key, root)
    if source in _LOST_HISTORY:
        agent.run("reset")
    wanted = {"cwd": str(seat.folder)}
    answer = agent.answer("open", wanted)
    identity = _identity(seat)
    if not answer.result["ok"]:
        return Message(f"FlowKit could not open the project {root}: {answer.result['error']['message']}\n\n{identity}")
    text = answer.result["text"]
    whole = f"{text.rstrip()}\n\n{identity}\n"
    if budget.holds(whole):
        return Message(whole, answer.confirm)
    ends = section_ends(lambda limit: agent.run("open", {**wanted, "limit_bytes": limit}))
    # Not confirmed: the kernel would take the missing sections for delivered and never repeat them.
    return Message(fit_sections(text, ends, budget, f"{_REST}\n\n{identity}\n"))


def worker_entry(services: Services, seat: Seat, parent: str) -> Message:
    """Tell a starting subagent how to use FlowKit in the project of its parent."""
    root = session_root(services, parent, seat.folder)
    if root is None or not is_approved(services.dispatch, root):
        return Message()
    services.bindings.save(seat.key, Binding(root, str(seat.folder)))
    return Message(
        f"FlowKit serves the project {root}. Its commands are available as tools named `flowkit_<command>`. This "
        f"subagent has a FlowKit session key of its own, `{seat.key}`; every call takes it as `_session`. The key of "
        "the parent agent belongs to the parent only. An assignment given with the task is opened with `flowkit_open` "
        "and its id in `assignment`, and finished with `flowkit_assignments_complete`. A skill address given with the "
        "task is opened with `flowkit_open`.")
