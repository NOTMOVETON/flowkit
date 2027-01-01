"""Build the command line from the kernel's command table and the commands of the wrappers."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Sequence

from flowkit import __version__
from flowkit.kernel import api

from .. import hosts
from .session import RULE

COMMAND = "_command"
_AUDIENCES = {"human": " (for a person in a terminal)", "tool": " (for programs, not for agents)"}
_DESCRIPTION = "Give agents instructions, state and storage."
_EPILOG = ("`flowkit help COMMAND` shows the arguments of a command. An agent starts with `flowkit open`. FlowKit "
           "remembers per session key which texts a conversation has received. The key comes from --session, else from "
           f"FLOWKIT_SESSION. {RULE} Agents that work at the same time need keys of their own. A new conversation "
           "under an old key begins with `flowkit reset`.")


class _Verb(argparse.ArgumentParser):
    """The parser of one kernel command.

    argparse fills positional arguments from the left. When one that may be left out stands before a
    required one, as in ``search [INSTANCE] QUERY``, a single word is meant for the required one.
    """

    leading: tuple[str, str] | None = None

    def parse_known_args(self, args: Any = None, namespace: Any = None) -> tuple[argparse.Namespace, list[str]]:
        """Parse, then move a single word to where it belongs."""
        found, rest = super().parse_known_args(args, namespace)
        if self.leading is not None:
            optional, required = self.leading
            if not hasattr(found, required):
                if not hasattr(found, optional):
                    self.error(f"the following arguments are required: {required.upper()}")
                setattr(found, required, getattr(found, optional))
                delattr(found, optional)
        return found, rest


def build_parser() -> tuple[argparse.ArgumentParser, dict[str, argparse.ArgumentParser]]:
    """Create the parser and return it with the parsers of the single commands by name."""
    parser = argparse.ArgumentParser(prog="flowkit", description=_DESCRIPTION, epilog=_EPILOG)
    parser.add_argument("--version", action="version", version=f"FlowKit {__version__}")
    _add_common(parser, root=None, session=None, json=False)
    verbs = parser.add_subparsers(dest=COMMAND, required=True, metavar="COMMAND", parser_class=_Verb)
    single: dict[str, argparse.ArgumentParser] = {}
    feedback = None
    for command in api.COMMANDS:
        about = command.description + _AUDIENCES.get(command.audience, "")
        name = command.name
        if name.startswith("feedback."):
            if feedback is None:
                description = "Record, review and close feedback."
                group = single["feedback"] = verbs.add_parser("feedback", help=description, description=description)
                feedback = group.add_subparsers(required=True, metavar="COMMAND")
            verb = feedback.add_parser(name.removeprefix("feedback."), help=about, description=about,
                                       usage=_usage(command, name.replace(".", " ", 1)))
            verbs.choices[name] = verb
            verb.set_defaults(**{COMMAND: name})
        else:
            verb = verbs.add_parser(name, help=about, description=about, usage=_usage(command, name))
        single[name] = verb
        _add_arguments(verb, command)
        # The same options after the command. A default here would hide a value given before it.
        _add_common(verb, root=argparse.SUPPRESS, session=argparse.SUPPRESS, json=argparse.SUPPRESS)
    single.update(_add_wrappers(verbs))
    return parser, single


def common_first(argv: Sequence[str]) -> list[str]:
    """Move the common options before the command, so that they may stand between any other words."""
    words, moved, rest = list(argv), [], []
    while words:
        word = words.pop(0)
        if word == "--":
            return [*moved, *rest, word, *words]
        if word == "--json" or word.startswith(("--root=", "--session=")):
            moved.append(word)
        elif word in ("--root", "--session") and words:
            moved += [word, words.pop(0)]
        else:
            rest.append(word)
    return [*moved, *rest]


def _usage(command: api.Command, name: str) -> str:
    """Return the command line with what may be left out in brackets."""
    properties, required = command.arguments["properties"], command.arguments["required"]
    words = ["flowkit", name, "[options]"]
    words += [f"{_flag(name)} {name.upper()}" for name in required if name not in command.positional]
    for name in command.positional:
        word = name.upper() + (" ..." if properties[name].get("type") == "array" else "")
        words.append(word if name in required else f"[{word}]")
    return " ".join(words)


def _flag(name: str) -> str:
    return "--" + name.replace("_", "-")


def _add_common(parser: argparse.ArgumentParser, *, root: Any, session: Any, json: Any) -> None:
    group = parser.add_argument_group("common options")
    group.add_argument("--root", type=Path, default=root,
                       help="Project root. By default the nearest folder with flowkit.yaml.")
    group.add_argument("--session", default=session,
                       help="Key of the agent conversation, the same for all its commands. By default FLOWKIT_SESSION, "
                       "else a key of this terminal.")
    group.add_argument("--json", action="store_true", default=json, help="Print one JSON object.")


def _add_wrappers(verbs: Any) -> dict[str, argparse.ArgumentParser]:
    about = "Serve the agent commands as MCP tools on standard input and output."
    mcp = verbs.add_parser("mcp", help=about, description=about)
    mcp.add_argument("host", nargs="?", choices=sorted(hosts.HOSTS), help="Agent environment that starts the server.")
    about = "Answer a hook of an agent environment: its event on standard input, the answer on standard output."
    hook = verbs.add_parser("hook", help=about, description=about)
    hook.add_argument("host", choices=sorted(hosts.HOSTS), help="Agent environment that calls the hook.")
    hook.add_argument("event", nargs="?", help="Handler to run instead of the one for the event in the input.")
    about = "Show all commands, or how to use one."
    shown = verbs.add_parser("help", help=about, description=about)
    shown.add_argument("topic", nargs="*", metavar="COMMAND")
    # They change nothing here, but whoever writes them with every command may do so with this one too.
    _add_common(shown, root=argparse.SUPPRESS, session=argparse.SUPPRESS, json=argparse.SUPPRESS)
    return {"mcp": mcp, "hook": hook, "help": shown}


def _add_arguments(parser: _Verb, command: api.Command) -> None:
    required = command.arguments["required"]
    parser.leading = next(((one, other) for one, other in zip(command.positional, command.positional[1:])
                           if one not in required and other in required), None)
    for name, schema in command.arguments["properties"].items():
        kind = schema.get("type")
        # Suppressed defaults keep arguments that were not given out of the request.
        options: dict[str, Any] = {"help": _help(schema, kind), "default": argparse.SUPPRESS}
        if kind not in ("string", "boolean", "array"):
            options["type"] = _yaml
        if name in command.positional:
            if kind == "array":
                options["nargs"] = "+"
            # Not "?" or "*": argparse would settle an optional one as absent before an option that precedes it.
            parser.add_argument(name, metavar=name.upper(), **options).required = (
                name in required and (parser.leading is None or name != parser.leading[1]))
            continue
        if kind == "boolean":
            options["action"] = "store_true"
        elif kind == "array":
            options.update(nargs="+", action="extend")
        parser.add_argument(_flag(name), dest=name, required=name in required, **options)


def _help(schema: dict[str, Any], kind: str | None) -> str:
    """Return the description for argparse, which treats a percent sign as a placeholder."""
    text = schema.get("description", "")
    return (f"{text} Written as YAML." if kind == "object" else text).strip().replace("%", "%%")


def _yaml(value: str) -> Any:
    try:
        return api.load_value(value)
    except api.KernelError as exc:
        raise argparse.ArgumentTypeError(exc.message) from exc
