"""Run kernel commands for one agent and confirm the texts it received."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from pathlib import Path
import time
from typing import Any, Callable, Mapping

from flowkit.kernel import api

from .bindings import Bindings
from .sessions import SessionInfo

Dispatch = Callable[..., dict[str, Any]]
# Commands that remember what they told, but only once it is confirmed that the answer arrived.
_CONFIRMED = frozenset({"open", "wait", "changed"})


@dataclass(frozen=True)
class Services:
    """What wrappers need from outside. Tests replace the parts."""

    dispatch: Dispatch
    bindings: Bindings
    pause: Callable[[float], None] = time.sleep

    @classmethod
    def of_user(cls, kept: api.Kept | None = None) -> Services:
        """The real kernel and the folders of the current user.

        A process that serves many calls passes ``kept``, so that they share what is costly to load.
        """
        return cls(partial(api.dispatch, kept=kept), Bindings(api.UserPaths.from_environment().data / "sessions"))


@dataclass(frozen=True)
class Answer:
    """The result of a command. ``confirm`` is called once the result has reached the agent."""

    result: dict[str, Any]
    confirm: Callable[[], None] | None = None


@dataclass(frozen=True)
class Agent:
    """One agent, known by its session key, at work in one project.

    ``cancelled`` tells whether it has given up the call that is running.
    """

    dispatch: Dispatch
    key: str | None
    root: Path | None
    cancelled: Callable[[], bool] | None = None
    session_info: SessionInfo | None = None

    def run(self, command: str, args: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Run a command and return its result as it is."""
        extra = {} if self.session_info is None else {"session_info": self.session_info}
        return self.dispatch(command, dict(args or {}), session=self.key, root=self.root,
                             cancelled=self.cancelled, **extra)

    def answer(self, command: str, args: Mapping[str, Any] | None = None) -> Answer:
        """Run a command whose result goes to the agent."""
        return deliverable(self, command, self.run(command, args))


def deliverable(agent: Agent, command: str, result: dict[str, Any]) -> Answer:
    """Take the delivery token out of a result and turn it into the confirmation."""
    if command not in _CONFIRMED or not result["ok"] or "token" not in result:
        return Answer(result)
    shown = {key: value for key, value in result.items() if key != "token"}

    def confirm() -> None:
        # Without a confirmation the same is only told once more, so a failure is harmless.
        agent.run("ack", {"token": result["token"]})

    return Answer(shown, confirm)
