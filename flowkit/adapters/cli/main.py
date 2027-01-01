"""Run one command of the kernel or of a wrapper from the command line."""

from __future__ import annotations

import os
import sys
from typing import Any, Mapping, Sequence, TextIO

from flowkit.kernel import api

from .. import hosts
from ..common.agent import Agent, Services
from ..common.host import Host, run_hook
from ..mcp import serve
from .consent import agreed, at_terminal, entered
from .parser import COMMAND, build_parser, common_first
from .progress import show_progress
from .render import render
from .session import default_key, feedback_session, is_shared

__all__ = ["main", "render"]

# A server lets go of a loaded search model after this time without a search: each open session has one of its own.
_IDLE_SECONDS = 600


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command and return the exit code."""
    parser, single = build_parser()
    options = vars(parser.parse_args(common_first(sys.argv[1:] if argv is None else argv)))
    command = options.pop(COMMAND)
    if command == "help":
        words = options["topic"]
        topic = ".".join(words)
        if words and topic not in single:
            parser.error(f"there is no command {' '.join(words)!r}")
        (single[topic] if topic else parser).print_help()
        return 0
    try:
        if command == "mcp":
            return _serve(hosts.HOSTS.get(options["host"], Host()))
        if command == "hook":
            return run_hook(hosts.HOSTS[options["host"]], options["event"], Services.of_user(), sys.stdin,
                            sys.stdout, sys.stderr)
        root, session, machine = (options.pop(key) for key in ("root", "session", "json"))
        session = session if session is not None else os.environ.get("FLOWKIT_SESSION") or default_key()
        info = feedback_session(session, root) if command == "feedback.add" else None
        return _run(command, options, Agent(_dispatch, session, root, session_info=info), machine=machine)
    except KeyboardInterrupt:
        return 130
    except api.KernelError as exc:  # The folders of the user are not usable at all.
        print(f"flowkit: {exc.message}", file=sys.stderr)
        return 1


def _serve(host: Host) -> int:
    """Run the MCP server. Whatever else the process prints must not mix with its messages."""
    stdout, sys.stdout = sys.stdout, sys.stderr
    try:
        return serve(host, Services.of_user(api.Kept(_IDLE_SECONDS)), os.environ, sys.stdin, stdout)
    finally:
        sys.stdout = stdout


def _dispatch(command: str, args: dict[str, Any], **where: Any) -> dict[str, Any]:
    """Run a kernel command; whoever types into a terminal and reads the answer there counts as a person."""
    if command == "update":
        from .update import setup
        where["setup"] = setup
    return api.dispatch(command, args, human=at_terminal(), confirm=agreed, enter=entered,
                        progress=show_progress if sys.stderr.isatty() else None, **where)


def _run(command: str, args: Mapping[str, Any], agent: Agent, *, machine: bool) -> int:
    answer = agent.answer(command, args)
    result = answer.result
    if "exit_code" in result and not machine:
        # A program ran here in the foreground. What there was to say, it has said itself.
        return result["exit_code"]
    if not _print(render(result, machine=machine), sys.stdout if result["ok"] or machine else sys.stderr):
        return 1
    if answer.confirm is not None:
        answer.confirm()
    if command == "open" and result["ok"] and is_shared(agent.key):
        print("flowkit: no --session was given, so texts that any conversation received under the shared key "
              f"{agent.key} are left out. Pass --session KEY, or --full to get everything.", file=sys.stderr)
    return result.get("exit_code", 0) if result["ok"] else 1


def _print(text: str, stream: TextIO) -> bool:
    """Print a text and tell whether a reader was there."""
    try:
        print(text, file=stream, flush=True)
    except BrokenPipeError:
        # Keep the interpreter from failing again while it closes the stream.
        os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())
        return False
    return True
