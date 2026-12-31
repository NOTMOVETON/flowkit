"""How a command is declared. Adapters build their interface from these declarations alone."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, Literal, Sequence

if TYPE_CHECKING:
    from ..api import Kernel

Run = Callable[["Kernel", "str | None", dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class Command:
    """One command of the kernel.

    ``audience`` tells who may run it: an agent, a person in a terminal, or a ``tool`` such as git,
    whose commands agents are not told about. ``project`` tells whether it needs an existing project,
    can use one, or creates a new one. ``positional`` orders the arguments that a command line
    accepts without a flag.
    """

    name: str
    description: str
    arguments: dict[str, Any]
    run: Run
    audience: Literal["agent", "human", "tool"] = "agent"
    project: Literal["required", "optional", "new"] = "required"
    positional: tuple[str, ...] = ()


def arguments(properties: dict[str, dict], required: Sequence[str] = ()) -> dict[str, Any]:
    """Build the closed JSON schema of command arguments."""
    return {"type": "object", "additionalProperties": False, "required": list(required), "properties": properties}


def text(description: str) -> dict[str, Any]:
    """The schema of a nonempty text argument."""
    return {"type": "string", "pattern": r"\S", "description": description}


def flag(description: str) -> dict[str, Any]:
    """The schema of an optional switch."""
    return {"type": "boolean", "description": description}
