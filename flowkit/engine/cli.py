"""Local administration and direct, host-independent access to FlowKit."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

from flowkit import __version__

from . import api, packages
from .files import dump_yaml, load_yaml, project_lock, read_yaml, write_text
from .model import EngineError

BUNDLED = {"core@1.0.0": Path(__file__).parent / "bundled/core-1.0.0"}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="flowkit-engine", description=__doc__)
    parser.add_argument("--version", action="version", version=f"FlowKit engine {__version__}")
    parser.add_argument("--root", type=Path, help="Project root. Otherwise find the nearest flowkit.yaml.")
    parser.add_argument("--session", default=os.environ.get("FLOWKIT_SESSION"),
                        help="Use one stable key per agent history. Defaults to FLOWKIT_SESSION.")
    parser.add_argument("--json", action="store_true", help="Print one machine-readable object.")
    verbs = parser.add_subparsers(dest="verb", required=True)
    init = verbs.add_parser("init", help="Create a standalone project with Core.")
    init.add_argument("--core-source", type=Path, help="Use a reviewed independent Core release.")
    verify = verbs.add_parser("validate", help="Validate a package source or the entire project.")
    verify.add_argument("source", type=Path, nargs="?")
    add = verbs.add_parser("install", help="Install an immutable local release into the project.")
    sources = add.add_mutually_exclusive_group(required=True)
    sources.add_argument("source", type=Path, nargs="?")
    sources.add_argument("--bundled", choices=sorted(BUNDLED))
    verbs.add_parser("list", help="List installed package references and digests.")
    select = verbs.add_parser("select", help="Change one instance to another installed version.")
    select.add_argument("instance")
    select.add_argument("ref")
    select.add_argument("--expected", required=True)
    trust = verbs.add_parser("trust", help="Allow a reviewed package digest to execute Python as this user.")
    trust.add_argument("ref")
    trust.add_argument("--digest", required=True)
    verbs.add_parser("revoke", help="Revoke approval for a package release.").add_argument("ref")
    for action, purpose in (("allow-path", "Approve"), ("revoke-path", "Revoke")):
        verbs.add_parser(action, help=f"{purpose} an external directory for project instructions.").add_argument(
            "directory", type=Path)
    verbs.add_parser("tools", help="Inspect the engine operation catalog.")
    entry = verbs.add_parser("open", help="Get a project's context, or open a skill or an assignment.")
    entry.add_argument("address", nargs="?")
    entry.add_argument("--assignment-id")
    entry.add_argument("--mode", choices=["open", "delegated"])
    entry.add_argument("--full", action="store_true")
    entry.add_argument("--limit-bytes", type=int)
    data = entry.add_mutually_exclusive_group()
    data.add_argument("--inputs", help="Skill inputs as one YAML or JSON mapping.")
    data.add_argument("--inputs-file", type=Path)
    verbs.add_parser("brief", help="Inspect a public contract.").add_argument("address")
    request = verbs.add_parser("request", help="Call a named agent operation. See tools for argument schemas.")
    request.add_argument("name")
    data = request.add_mutually_exclusive_group()
    data.add_argument("--args", help="Operation arguments as one YAML or JSON mapping.")
    data.add_argument("--args-file", type=Path)
    return parser


def _init(root: Path, source: Path | None) -> dict:
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    marker = root / "flowkit.yaml"
    if marker.is_symlink() or marker.exists():
        raise EngineError("already_initialized", "A flowkit.yaml already exists here. Use validate or open.")
    source = source or BUNDLED["core@1.0.0"]
    candidate = packages.validate_package(source)
    if candidate.manifest["id"] != "core" or not candidate.manifest.get("entry"):
        raise EngineError("invalid_core", "Select a Core package with an entry skill.")
    installed = packages.install_package(root, source)
    if installed["digest"] != candidate.digest or installed["ref"] != candidate.ref:
        raise EngineError("source_changed", "Core changed during initialization. Review the installed release.")
    config = {"format": 1, "entry": ["core"], "instances": {"core": {"package": candidate.ref}}}
    with project_lock(root):
        write_text(root, "flowkit.yaml", dump_yaml(config), exclusive=True)
    return {"root": str(root), "core": candidate.ref, "digest": candidate.digest}


def _admin(root: Path, options: argparse.Namespace) -> dict:
    verb = options.verb
    if verb == "init":
        return _init(root, options.core_source)
    if verb == "validate":
        if options.source is not None:
            pkg = packages.validate_package(options.source)
            return {"ref": pkg.ref, "digest": pkg.digest}
        project = packages.load_project(root)
        return {"root": str(root), "instances": {k: v.package.ref for k, v in project.instances.items()}}
    if verb == "install":
        source = BUNDLED[options.bundled] if options.bundled else options.source
        return packages.install_package(root, source)
    if verb == "list":
        return {"packages": packages.list_packages(root)}
    if verb == "select":
        return packages.select_package(root, options.instance, options.ref, options.expected)
    if verb == "trust":
        return packages.trust_package(root, options.ref, options.digest)
    if verb == "revoke":
        return packages.revoke_package(root, options.ref)
    if verb in {"allow-path", "revoke-path"}:
        return packages.allow_external(root, options.directory.absolute(), revoke=verb == "revoke-path")
    if verb == "tools":
        return {"tools": api.TOOLS}
    raise EngineError("unknown_operation", "Unknown administrative command.")


def _mapping(text: str | None, path: Path | None) -> dict | None:
    if path is not None:
        return read_yaml(path.parent, path.name)
    return load_yaml(text) if text is not None else None


def _operation(options: argparse.Namespace) -> tuple[str, dict]:
    if options.verb == "request":
        if options.name not in api.TOOLS:
            raise EngineError("unknown_operation", "Choose an operation listed by tools.")
        return options.name, _mapping(options.args, options.args_file) or {}
    if options.verb == "brief":
        return "brief", {"address": options.address}
    args = {k: v for k in ("address", "assignment_id", "full", "mode", "limit_bytes")
            if (v := getattr(options, k)) is not None}
    values = _mapping(options.inputs, options.inputs_file)
    if values is not None:
        args["inputs"] = values
    return "open", args


def _root(options: argparse.Namespace) -> Path:
    if options.root is not None:
        return options.root.expanduser().resolve()
    if options.verb in {"tools", "init"} or (options.verb == "validate" and options.source is not None):
        return Path.cwd()
    root = api.discover(Path.cwd())
    if root is None:
        raise EngineError("project_not_found", "Use --root DIRECTORY or run inside a FlowKit project.")
    return root


def _print(result: dict, machine: bool, *, context: bool = False) -> None:
    if machine:
        output = json.dumps(result, ensure_ascii=False, allow_nan=False)
    elif context and result["ok"]:
        output = result["text"]
    else:
        output = dump_yaml(result).rstrip()
    stream = sys.stdout if result["ok"] or machine else sys.stderr
    if not output.endswith("\n"):
        output += "\n"
    if stream.write(output) != len(output):
        raise BrokenPipeError()
    stream.flush()


def main(argv: list[str] | None = None) -> int:
    options = _parser().parse_args(argv)
    try:
        root = _root(options)
        if options.verb not in {"open", "brief", "request"}:
            _print({"ok": True, **_admin(root, options)}, options.json)
            return 0
        if not options.session:
            raise EngineError("missing_session", "Supply --session KEY before the command or set FLOWKIT_SESSION.")
        name, args = _operation(options)
        result = api.dispatch(root, options.session, name, args)
        token = result.pop("delivered", None) if name in {"open", "brief"} else None
        _print(result, options.json, context=name in {"open", "brief"})
        if token:
            ack = api.dispatch(root, options.session, "acknowledge", {"delivered": token})
            if not ack["ok"]:
                print("Context was written but could not be acknowledged. It may be repeated.", file=sys.stderr)
        return 0 if result["ok"] else 1
    except BrokenPipeError:
        return 1
    except (EngineError, OSError, RuntimeError) as exc:
        error = exc if isinstance(exc, EngineError) else EngineError("file_error", str(exc))
        _print({"ok": False, "error": error.as_dict()}, options.json)
        return 1
