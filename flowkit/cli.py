"""Local command-line interface. All command results are emitted as YAML."""
import argparse
from pathlib import Path
import shlex
import sqlite3
import sys

from . import __version__
from .engine import Engine, OPERATIONS
from .packages import schema
from .storage_error import FlowError
from .tracing import Trace
from .yamlio import load, dump


def payload_options(command, name):
    group = command.add_mutually_exclusive_group()
    group.add_argument(f"--{name}", help=f"Literal {name} text")
    group.add_argument(f"--{name}-file", help="Read Markdown or structured YAML from this file")


def request_option(command):
    command.add_argument("--request-id", help="Safely replay a mutation with the same ID and arguments")


def parser():
    root = argparse.ArgumentParser(description="Local agent workflows, instruction contexts and versioned notes")
    root.add_argument("--version", action="version", version=f"FlowKit {__version__}")
    root.add_argument("--workspace", default=".", help="Initialized workspace (default: current directory)")
    root.add_argument("--trace", action="store_true", help="Record this call in your local debug store")
    root.add_argument("--trace-parent", help="Record this call under a previous trace ID")
    root.add_argument("--actor", help="Executor label for this traced call")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("guide", help="Show instructions for a FlowKit agent")
    init = commands.add_parser("init", help="Initialize a workspace")
    init.add_argument("path")
    for name, operation, help_text in (
        ("install", "extension.install", "Install a versioned extension directory"),
        ("register", "instance.register", "Register an instance.yaml file or its directory"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("path")
        command.set_defaults(operation=operation)
        request_option(command)

    context = commands.add_parser("context", help="Read instance, skill or placement instructions")
    context.add_argument("instance")
    kind = context.add_mutually_exclusive_group()
    kind.add_argument("--skill")
    kind.add_argument("--for", dest="purpose", choices=["place"])
    context.add_argument("--role", help="Select one placement role")
    context.add_argument("--type", help="Include instructions for this material type during placement")

    state = commands.add_parser("state", help="Read or checkpoint the active work and its roadmaps")
    state.add_argument("instance")
    state.add_argument("roles", nargs="*", metavar="ROLE")
    state.add_argument("--save", metavar="CHANGES.yaml", help="Save a list of {role, expected, value} documents")
    request_option(state)

    start = commands.add_parser("start", help="Start an independent instance skill")
    start.add_argument("instance")
    start.add_argument("skill")
    start.set_defaults(operation="run.start")
    payload_options(start, "input")
    request_option(start)

    resume = commands.add_parser("resume", help="Read the instructions and checkpoint of an existing run")
    resume.add_argument("run")
    resume.set_defaults(operation="run.context")

    delegate = commands.add_parser("delegate", help="Start a child run through a configured connection")
    delegate.add_argument("run")
    delegate.add_argument("connection")
    delegate.add_argument("--revision", type=int, required=True)
    delegate.set_defaults(operation="run.call")
    payload_options(delegate, "input")
    request_option(delegate)

    finish = commands.add_parser("finish", help="Complete a run and return its result")
    finish.add_argument("run")
    finish.add_argument("--revision", type=int, required=True)
    finish.set_defaults(operation="run.finish")
    payload_options(finish, "result")
    request_option(finish)

    place = commands.add_parser("place", help="Publish a Markdown file in its recipient instance")
    place.add_argument("instance")
    place.add_argument("path", metavar="SOURCE")
    place.add_argument("--to", required=True, help="Destination Markdown path relative to the instance")
    place.add_argument("--role")
    place.set_defaults(operation="material.place")
    request_option(place)

    trace = commands.add_parser("trace", help="Inspect a local debug trace")
    trace.add_argument("id")
    trace.add_argument("--details", action="store_true", help="Include arguments and exact returned contexts")
    commands.add_parser("operations", help="Show required and optional operation fields")
    schemas = commands.add_parser("schema", help="Print a validation schema as YAML")
    schemas.add_argument("name", choices=["extension", "instance", "material", "run"])
    call = commands.add_parser("call", help="Call an operation with YAML or @request.yaml")
    call.add_argument("operation")
    call.add_argument("--args", default="{}")
    request_option(call)
    return root


def request(args):
    if args.command == "call":
        raw = Path(args.args[1:]).read_text(encoding="utf-8") if args.args.startswith("@") else args.args
        return args.operation, load(raw)
    if args.command == "state":
        if args.save:
            if args.roles:
                raise FlowError("Select roles in the changes file when using --save")
            document = load(Path(args.save).read_text(encoding="utf-8"))
            return "state.save", {"instance": args.instance, "documents": document}
        return "state.read", {"instance": args.instance, "roles": args.roles or ["active"]}
    operation = getattr(args, "operation", args.command)
    if args.command == "context":
        if (args.role or args.type) and args.purpose != "place":
            raise FlowError("--role and --type require --for place")
        if args.purpose == "place":
            operation = "placement.context"
        elif args.skill:
            operation = "skill.context"
        else:
            operation = "instance.context"
    if operation not in OPERATIONS:
        return operation, {}
    required, optional = OPERATIONS[operation]
    values = {key: getattr(args, key) for key in required + optional if getattr(args, key, None) is not None}
    if args.command == "register" and Path(values["path"]).is_dir():
        values["path"] = str(Path(values["path"]) / "instance.yaml")
    return operation, values


def worker_command(workspace, run, trace_id=None):
    command = [sys.executable, "-m", "flowkit", "--workspace", str(Path(workspace).resolve())]
    if trace_id:
        command.extend(["--trace-parent", trace_id])
    return shlex.join([*command, "resume", run])


def main():
    args = parser().parse_args()
    engine = None
    tracer = None
    trace_id = None
    try:
        operation, arguments = request(args)
        if args.command == "trace":
            tracer = Trace(args.workspace, create=False)
            result = tracer.show(args.id, args.details)
        else:
            if args.trace or args.trace_parent:
                traced_workspace = args.path if args.command == "init" else args.workspace
                tracer = Trace(traced_workspace, create=True)
                trace_id = tracer.start(args.trace_parent, args.actor, operation, arguments)
            if args.command == "operations":
                result = {key: {"required": required, "optional": optional}
                          for key, (required, optional) in OPERATIONS.items()}
            elif args.command == "schema":
                result = schema(args.name)
            elif args.command == "guide":
                result = {"instructions": Path(__file__).with_name("agent-guide.md").read_text(encoding="utf-8")}
            elif args.command == "init":
                engine = Engine(args.path, create=True)
                result = {"workspace": str(engine.store.root), "format_version": 1}
                if engine.bootstrap_view_errors:
                    result["view_errors"] = engine.bootstrap_view_errors
            else:
                engine = Engine(args.workspace)
                result = engine.call(operation, arguments, getattr(args, "request_id", None))
                payload = result["result"] if result.get("committed") is True and "result" in result else result
                if operation == "run.call" and "worker_command" in payload:
                    payload["worker_command"] = worker_command(args.workspace, payload["child"]["id"], trace_id)
                elif args.command == "start":
                    payload["worker_command"] = worker_command(args.workspace, payload["id"], trace_id)
        response = {"ok": True, "result": result}
    except (FlowError, OSError, UnicodeError, sqlite3.Error) as exc:
        response = {"ok": False, "error": str(exc)}
    finally:
        if engine:
            engine.close()
    if tracer:
        try:
            if trace_id:
                response["trace_id"] = trace_id
                tracer.finish(trace_id, response)
        except (OSError, sqlite3.Error) as exc:
            response["trace_error"] = str(exc)
        finally:
            tracer.db.close()
    sys.stdout.write(dump(response))
    if not response["ok"]:
        raise SystemExit(1)
