"""Administrative commands and isolated entry points for the Codex adapter."""

import argparse
import json
from pathlib import Path
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="flowkit-codex")
    commands = parser.add_subparsers(dest="action", required=True)
    for name, description in (
        ("activate", "Allow Codex to use a specific FlowKit project"),
        ("deactivate", "Revoke access and remove the project's thread bindings"),
    ):
        commands.add_parser(name, help=description).add_argument("project", type=Path)
    commands.add_parser("status", help="List activated projects")
    stage_command = commands.add_parser("stage", help="Build a local Codex marketplace")
    stage_command.add_argument("directory", type=Path)
    stage_command.add_argument(
        "--refresh", action="store_true", help="Replace a previously staged, unmodified marketplace"
    )
    commands.add_parser("hook", help="Read one Codex startup event from stdin")
    commands.add_parser("serve", help="Serve MCP tools over stdio")
    args = parser.parse_args(argv)
    if args.action == "hook":
        from . import hooks

        return hooks.main(sys.stdin, sys.stdout)
    if args.action == "serve":
        from . import mcp

        return mcp.serve(sys.stdin, sys.stdout)

    from . import registry, stage

    try:
        if args.action == "stage":
            result = stage.build(args.directory, refresh=args.refresh)
        elif args.action == "activate":
            result = registry.activate(args.project)
        elif args.action == "deactivate":
            result = registry.deactivate(args.project)
        else:
            result = registry.status()
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"flowkit-codex: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0
