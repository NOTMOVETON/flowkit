"""Build an argument parser from ``COMMANDS``, run one command and print its result."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Any, Sequence

from flowkit import __version__
from flowkit.kernel import api


def build_parser() -> argparse.ArgumentParser:
    """Create one subcommand per kernel command."""
    parser = argparse.ArgumentParser(prog="flowkit", description="Give agents instructions, state and storage.")
    parser.add_argument("--version", action="version", version=f"FlowKit {__version__}")
    parser.add_argument("--root", type=Path, help="Project root. By default the nearest folder with flowkit.yaml.")
    parser.add_argument("--session", default=os.environ.get("FLOWKIT_SESSION"),
                        help="Key of the agent conversation. Defaults to FLOWKIT_SESSION.")
    parser.add_argument("--json", action="store_true", help="Print one JSON object.")
    verbs = parser.add_subparsers(dest="_command", required=True, metavar="COMMAND")
    for command in api.COMMANDS:
        note = " (interactive terminal only)" if command.audience == "human" else ""
        verb = verbs.add_parser(command.name, help=command.description + note, description=command.description + note)
        _add_arguments(verb, command)
    return parser


def _add_arguments(parser: argparse.ArgumentParser, command: api.Command) -> None:
    required = command.arguments["required"]
    for name, schema in command.arguments["properties"].items():
        kind = schema.get("type")
        # Suppressed defaults keep arguments that were not given out of the request.
        options: dict[str, Any] = {"help": schema.get("description"), "default": argparse.SUPPRESS}
        if kind not in ("string", "boolean", "array"):
            options["type"] = _yaml
        if name in command.positional:
            if kind == "array":
                options["nargs"] = "+" if name in required else "*"
            elif name not in required:
                options["nargs"] = "?"
            parser.add_argument(name, metavar=name.upper(), **options)
            continue
        if kind == "boolean":
            options["action"] = "store_true"
        elif kind == "array":
            options["nargs"] = "+"
        parser.add_argument("--" + name.replace("_", "-"), dest=name, required=name in required, **options)


def _yaml(value: str) -> Any:
    if value == argparse.SUPPRESS:
        return argparse.SUPPRESS  # argparse passes the default of an absent positional through its type
    try:
        return api.load_value(value)
    except api.KernelError as exc:
        raise argparse.ArgumentTypeError(exc.message) from exc


def render(result: dict[str, Any], *, machine: bool) -> str:
    """Format a result: JSON for programs; for readers its text, else YAML."""
    if machine:
        return json.dumps(result, ensure_ascii=False, allow_nan=False)
    if not result["ok"]:
        return api.dump({"error": result["error"]}).rstrip("\n")
    if isinstance(result.get("text"), str):
        return result["text"].rstrip("\n")
    return api.dump({key: value for key, value in result.items() if key != "ok"}).rstrip("\n")


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command and return the exit code."""
    options = vars(build_parser().parse_args(argv))
    root, session, machine = (options.pop(key) for key in ("root", "session", "json"))
    command = options.pop("_command")
    human = sys.stdin.isatty() and sys.stdout.isatty()
    result = api.dispatch(command, options, session=session, human=human, root=root)
    stream = sys.stdout if result["ok"] or machine else sys.stderr
    try:
        print(render(result, machine=machine), file=stream, flush=True)
    except BrokenPipeError:
        # The reader is gone. Keep the interpreter from failing again while it closes stdout.
        os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())
        return 1
    return 0 if result["ok"] else 1
