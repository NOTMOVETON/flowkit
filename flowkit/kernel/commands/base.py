"""How a command is declared. Adapters build their interface from these declarations alone."""

from __future__ import annotations

from dataclasses import dataclass
import re
import shlex
from typing import TYPE_CHECKING, Any, Callable, Literal, Mapping, Sequence

from ..extensions.sources import without_password
from ..schema import json_text

if TYPE_CHECKING:
    from ..api import Kernel

Run = Callable[["Kernel", "str | None", dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class Command:
    """One command of the kernel.

    ``audience`` distinguishes commands offered to agents as tools (``agent``), commands for people and
    agents in a shell (``cli``), commands for people in a terminal (``human``) and commands for other
    programs such as git (``tool``). ``project`` tells whether a command needs an existing project,
    can use one, or creates a new one. ``positional`` orders the arguments that a command line
    accepts without a flag.

    A read command that gives out project content must call kernel.require_approved() itself.
    The project field only controls how the project is found.
    """

    name: str
    description: str
    arguments: dict[str, Any]
    run: Run
    audience: Literal["agent", "cli", "human", "tool"] = "agent"
    project: Literal["required", "optional", "new"] = "required"
    positional: tuple[str, ...] = ()


_SECRET_KEY = re.compile(r"key|token|secret|password", re.IGNORECASE)


def command_line(command: Command, args: Mapping[str, Any]) -> str:
    """Write a call as a person types it. Arguments that make no sense there are left out.

    A value set under a key whose name looks like a secret, or the password in an address, is never repeated:
    the line may end up in the context of an agent or in a log.
    """
    known = {name: value for name, value in args.items() if name in command.arguments["properties"]}
    if "value" in known and _SECRET_KEY.search(str(known.get("key", ""))):
        known["value"] = "<value>"
    words = []
    for value in (known.pop(name) for name in command.positional if name in known):
        # The words of a list go to a program, so its options must not be taken for those of the command.
        words += ["--", *map(_word, value)] if isinstance(value, list) else [_word(value)]
    for name, value in known.items():
        option = "--" + name.replace("_", "-")
        words += [option] if value is True else [option, _word(value)] if value is not False else []
    return " ".join(["flowkit", command.name, *words])


def _word(value: Any) -> str:
    return shlex.quote(without_password(value if isinstance(value, str) else json_text(value)))


def arguments(properties: dict[str, dict], required: Sequence[str] = ()) -> dict[str, Any]:
    """Build the closed JSON schema of command arguments."""
    return {"type": "object", "additionalProperties": False, "required": list(required), "properties": properties}


def text(description: str) -> dict[str, Any]:
    """The schema of a nonempty text argument."""
    return {"type": "string", "pattern": r"\S", "description": description}


def flag(description: str) -> dict[str, Any]:
    """The schema of an optional switch."""
    return {"type": "boolean", "description": description}
