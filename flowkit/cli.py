"""Local command-line interface with readable agent contexts and structured calls."""
import argparse
from pathlib import Path
import shlex
import sqlite3
import sys

from . import __version__, guidance, instruction_report, packages
from .context_output import compact_worker_context, render_context
from .response_output import render_response
from .engine import Engine, OPERATIONS
from .packages import schema
from .storage_error import FlowError
from .tracing import Trace
from .yamlio import load, dump


CONTEXT_OPERATIONS = {"instance.context", "skill.context", "run.context"}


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
    root.add_argument("--format", choices=["markdown", "yaml"], default="markdown",
                      help="Response format (default: readable Markdown)")
    root.add_argument("--full-context", action="store_true", help="Include diagnostic fields in instance, skill or run context")
    commands = root.add_subparsers(dest="command", required=True)
    guide = commands.add_parser("guide", help="Show instructions for a FlowKit agent")
    guide.add_argument("topic", nargs="?", help="Read a specific guide topic")
    instances = commands.add_parser("instances", help="List registered instances")
    instances.set_defaults(operation="instance.list")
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

    create = commands.add_parser("create", help="Create and register an instance of an installed extension")
    create.add_argument("extension", help="Exact installed package ID (name@version)")
    create.add_argument("id", help="New instance ID")
    create.add_argument("path", help="Path for a new instance directory")
    create.add_argument("--project", help="Project path for the template (default: instance directory)")
    create.set_defaults(operation="instance.create")
    request_option(create)

    context = commands.add_parser("context", help="Read instance, skill or placement instructions")
    context.add_argument("instance")
    kind = context.add_mutually_exclusive_group()
    kind.add_argument("--skill")
    kind.add_argument("--for", dest="purpose", choices=["place"])
    context.add_argument("--role", help="Select one placement role")
    context.add_argument("--type", help="Include instructions for this material type during placement")
    focus = context.add_mutually_exclusive_group()
    focus.add_argument("--section", choices=["project", "instructions", "skills", "connections", "work", "plans", "runs", "materials"],
                       help="Read one complete section of the instance context")
    focus.add_argument("--source", help="Read the exact permitted source ID listed in instance context")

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
    place.add_argument("--type", help="Select the material type for the note")
    place.add_argument("--metadata", metavar="FILE.yaml", help="Read note metadata from a YAML mapping")
    place.set_defaults(operation="material.place")
    request_option(place)

    for name, operation, help_text in (
        ("read", "material.get", "Read an exact note version in an instance"),
        ("graph", "graph", "Find links to and from an exact note version"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("instance")
        command.add_argument("reference", metavar="ID@VERSION")
        command.set_defaults(operation=operation)
        if name == "graph":
            command.add_argument("--direction", choices=["outgoing", "incoming", "both"])
            command.add_argument("--relation", help="Filter by relation name or an exact relation ID")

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


def request(args, input_files):
    def read_input(path):
        path = Path(path).resolve()
        text = path.read_text(encoding="utf-8")
        input_files[str(path)] = text
        return text

    if args.command == "call":
        raw = read_input(args.args[1:]) if args.args.startswith("@") else args.args
        return args.operation, load(raw)
    if args.command == "state":
        if args.save:
            if args.roles:
                raise FlowError("Select roles in the changes file when using --save")
            document = load(read_input(args.save))
            return "state.save", {"instance": args.instance, "documents": document}
        return "state.read", {"instance": args.instance, "roles": args.roles or ["active"]}
    if args.command in {"read", "graph"}:
        identifier, separator, version = args.reference.rpartition("@")
        if not identifier or not separator or not version.isascii() or not version.isdecimal() or len(version) > 19:
            raise FlowError("Expected a note reference in the form ID@VERSION")
        args.id = identifier
        args.revision = int(version)
    operation = getattr(args, "operation", args.command)
    if args.command == "context":
        if (args.section or args.source) and (args.skill or args.purpose):
            raise FlowError("--section and --source select instance context; use them without --skill or --for")
        if (args.role or args.type) and args.purpose != "place":
            raise FlowError("--role and --type require --for place")
        if args.purpose == "place":
            operation = "placement.context"
        elif args.skill:
            operation = "skill.context"
        else:
            operation = "instance.context"
    if operation == "init":
        return operation, {"path": args.path}
    if operation == "schema":
        return operation, {"name": args.name}
    if operation not in OPERATIONS:
        return operation, {}
    required, optional = OPERATIONS[operation]
    values = {key: getattr(args, key) for key in required + optional if getattr(args, key, None) is not None}
    if args.command == "place" and args.metadata is not None:
        metadata = load(read_input(args.metadata))
        if not isinstance(metadata, dict):
            raise FlowError("Placement metadata must be a YAML mapping")
        values["metadata"] = metadata
    if args.command == "register" and Path(values["path"]).is_dir():
        values["path"] = str(Path(values["path"]) / "instance.yaml")
    return operation, values


def worker_command(workspace, run, trace_id=None):
    command = [sys.executable, "-m", "flowkit", "--workspace", str(Path(workspace).resolve())]
    if trace_id:
        command.extend(["--trace-parent", trace_id])
    return shlex.join([*command, "resume", run])


def compact_context(engine, operation, context):
    if operation == "instance.context":
        entries = context.get("entries")
        if entries is None:
            package = engine.store.get("package", context["configuration"]["extension"])
            entries = packages.public_skills(package)
        return {key: value for key, value in context.items()
                if key not in {"configuration", "configuration_digest"}}

    return compact_worker_context(context)


def main():
    args = parser().parse_args()
    engine = None
    tracer = None
    trace_id = None
    report_path = None
    trace_error = None
    request_error = None
    input_files = {}
    try:
        try:
            operation, arguments = request(args, input_files)
        except (FlowError, OSError, UnicodeError) as exc:
            operation, arguments = getattr(args, "operation", args.command), {}
            request_error = exc
        if args.command == "trace":
            tracer = Trace(args.workspace, create=False)
            result = tracer.show(args.id, args.details)
        else:
            traced_workspace = args.path if args.command == "init" else args.workspace
            try:
                report_path = instruction_report.configured_path(traced_workspace)
                if args.trace or args.trace_parent or report_path:
                    tracer = Trace(traced_workspace, create=True)
                    trace_id = tracer.start(args.trace_parent, args.actor, operation, arguments,
                                            command=shlex.join(["flowkit", *sys.argv[1:]]),
                                            infer_parent=report_path is not None)
            except (FlowError, OSError, UnicodeError, sqlite3.Error) as exc:
                if args.trace or args.trace_parent:
                    raise
                trace_error = str(exc)
            if request_error:
                raise request_error
            if args.command == "operations":
                result = {key: {"required": required, "optional": optional}
                          for key, (required, optional) in OPERATIONS.items()}
            elif args.command == "schema":
                result = schema(args.name)
            elif args.command == "guide":
                result = guidance.guide(args.topic)
            elif args.command == "init":
                engine = Engine(args.path, create=True)
                result = {"workspace": str(engine.store.root), "format_version": 1}
                if engine.bootstrap_view_errors:
                    result["view_errors"] = engine.bootstrap_view_errors
            else:
                engine = Engine(args.workspace, input_files=input_files if trace_id else None)
                result = engine.call(operation, arguments, getattr(args, "request_id", None))
                wrapped = result.get("committed") is True and "result" in result
                payload = result["result"] if wrapped else result
                if operation in CONTEXT_OPERATIONS and not args.full_context:
                    compact = compact_context(engine, operation, payload)
                    if wrapped:
                        result["result"] = compact
                    else:
                        result = compact
                if operation == "run.call" and "worker_command" in payload:
                    payload["worker_command"] = worker_command(args.workspace, payload["child"]["id"], trace_id)
                elif operation == "run.start":
                    payload["worker_command"] = worker_command(args.workspace, payload["id"], trace_id)
        response = {"ok": True, "result": result}
    except (FlowError, OSError, UnicodeError, sqlite3.Error) as exc:
        response = {"ok": False, "error": str(exc)}
    finally:
        if engine:
            engine.close()
    rendered_output = None
    if args.format == "markdown" and not args.full_context:
        rendered_output = render_response(operation, response, arguments, args.workspace)
        if trace_id and (args.trace or args.trace_parent):
            rendered_output += f"\nTrace: {trace_id}\n"
    if trace_error:
        response["trace_error"] = trace_error
        if rendered_output is not None:
            rendered_output += f"\nTrace/report error: {trace_error}\n"
    if tracer:
        try:
            if trace_id:
                response["trace_id"] = trace_id
                if rendered_output is not None:
                    response["rendered_output"] = rendered_output
                tracer.finish(trace_id, response, operation=operation, files=input_files)
                if report_path:
                    tracer.write_report(report_path)
        except (FlowError, OSError, UnicodeError, sqlite3.Error) as exc:
            trace_error = str(exc)
            response["trace_error"] = trace_error
            if rendered_output is not None:
                rendered_output += f"\nTrace/report error: {trace_error}\n"
                response["rendered_output"] = rendered_output
                if trace_id:
                    try:
                        tracer.finish(trace_id, response, operation=operation, files=input_files)
                    except (FlowError, OSError, UnicodeError, sqlite3.Error):
                        pass
        finally:
            tracer.db.close()
    if trace_error:
        response["trace_error"] = trace_error
    sys.stdout.write(rendered_output if rendered_output is not None else dump(response))
    if not response["ok"]:
        raise SystemExit(1)
