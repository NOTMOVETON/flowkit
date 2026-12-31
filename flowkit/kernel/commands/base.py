"""How a command is declared. Adapters build their interface from these declarations alone."""

from __future__ import annotations

from dataclasses import dataclass
import shlex
from typing import TYPE_CHECKING, Any, Callable, Literal, Mapping, Sequence

from ..schema import json_text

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


def command_line(command: Command, args: Mapping[str, Any]) -> str:
    """Write a call as a person types it. Arguments that make no sense there are left out."""
    known = {name: value for name, value in args.items() if name in command.arguments["properties"]}
    words = [_word(known.pop(name)) for name in command.positional if name in known]
    for name, value in known.items():
        option = "--" + name.replace("_", "-")
        words += [option] if value is True else [option, _word(value)] if value is not False else []
    return " ".join(["flowkit", command.name, *words])


def _word(value: Any) -> str:
    return shlex.quote(value if isinstance(value, str) else json_text(value))


def arguments(properties: dict[str, dict], required: Sequence[str] = ()) -> dict[str, Any]:
    """Build the closed JSON schema of command arguments."""
    return {"type": "object", "additionalProperties": False, "required": list(required), "properties": properties}


def text(description: str) -> dict[str, Any]:
    """The schema of a nonempty text argument."""
    return {"type": "string", "pattern": r"\S", "description": description}


def flag(description: str) -> dict[str, Any]:
    """The schema of an optional switch."""
    return {"type": "boolean", "description": description}
