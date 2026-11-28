"""Render the CLI call tree and instruction texts from recorded responses."""

from collections import defaultdict
from html import escape
import json
import os
from pathlib import Path
import re
import shlex
from tempfile import NamedTemporaryFile
from urllib.parse import quote

from .storage_error import FlowError
from .tracing import payload
from .yamlio import load


def configured_path(workspace):
    root = Path(workspace).resolve()
    config = root / "flowkit.yaml"
    if not config.is_file():
        return None
    settings = load(config.read_text(encoding="utf-8"))
    if not isinstance(settings, dict) or "instruction_report" not in settings:
        return None
    name = settings["instruction_report"]
    if not isinstance(name, str) or not name.strip():
        raise FlowError("instruction_report must be a Markdown file path")
    path = root / name
    if path.suffix.lower() != ".md":
        raise FlowError("instruction_report must point to a Markdown file (.md)")
    return path.parent.resolve() / path.name


def sections(value, label="", *, summarized=False):
    """Visit fields that carry instructions in FlowKit's public response."""
    for field in ("instructions", "local_instructions", "instance_files", "sources"):
        items = value.get(field)
        for item in items if isinstance(items, list) else [items]:
            if isinstance(item, str):
                yield label + field, value.get("instruction_source"), None, item
            elif isinstance(item, dict):
                if summarized and field == "instance_files" and item.get("project_data"):
                    continue
                text = item.get("text", item.get("content"))
                if isinstance(text, str):
                    yield label + field, item.get("package_source", item.get("source", item.get("path"))), item.get("file"), text
    for field in ("caller", "core_ontology", "note", "type_info"):
        if isinstance(value.get(field), dict):
            yield from sections(value[field], label + field + ".", summarized=summarized)
    for field in ("roles", "relation_types", "connections"):
        items = value.get(field)
        if isinstance(items, dict):
            for name, item in items.items():
                if isinstance(item, dict):
                    yield from sections(item, f"{label}{field}.{name}.", summarized=summarized)
                    if field == "connections" and "available" not in item:
                        for alias, card in item.items():
                            if isinstance(card, dict):
                                yield from sections(card, f"{label}{field}.{name}.{alias}.", summarized=summarized)


def instruction_sections(operation, result, *, rendered=True):
    if operation in {"guide", "guide.get"}:
        source = result.get("instruction_source", ".agents/skills/flowkit/SKILL.md")
        yield "instructions", source, None, result["instructions"]
    elif operation == "instance.context" and "section" in result:
        selected = result["section"]
        if selected == "source":
            yield from sections({"sources": result.get("sources", [])})
        elif selected == "instructions":
            yield from sections({"instructions": result.get("instructions", [])})
            core = result.get("core_ontology", {})
            if core.get("instructions"):
                yield from sections({"instructions": core["instructions"]}, "core_ontology.")
        elif selected == "project":
            yield from sections({"instance_files": result.get("instance_files", [])}, summarized=rendered)
            for name, snapshot in result.get("parameter_files", {}).items():
                yield from sections({"instructions": snapshot}, f"parameter_files.{name}.")
    elif operation in {"instance.context", "skill.context", "run.context", "connection.describe",
                       "run.call", "extension.describe", "placement.context", "material.describe"}:
        yield from sections(result, summarized=rendered and operation in {"skill.context", "run.context"})
        if operation in {"skill.context", "run.context"}:
            data = result.get("run", result).get("input")
            if isinstance(data, dict):
                for name, value in data.items():
                    if (isinstance(value, dict) and {"instance", "directory", "subfolders"} <= value.keys()
                            and isinstance(value.get("instructions"), dict)):
                        yield from sections({"instructions": value["instructions"]}, f"input.{name}.")


def source_location(workspace, source, file, captured=None):
    from . import packages
    from .storage import Store
    # Absolute local filenames may contain literal # characters.
    if source and Path(source).is_absolute():
        local = Path(file or source)
        return (local, "original source") if local.is_file() else (None, "source unavailable")
    resource = source.split("#", 1)[0] if source else ""
    provider, separator, name = resource.partition("/")
    if not (separator and "@" in provider) and file:
        try:
            relative = Path(file).relative_to(workspace / ".flowkit/packages")
            parts = relative.parts
            provider, name = parts[0] + "@" + parts[1], "/".join(parts[2:])
            separator = "/"
        except (ValueError, IndexError):
            pass
    if separator and "@" in provider:
        store = Store(workspace)
        try:
            path, kind = packages.source_file(store, provider, name)
            # A historical report keeps its captured text even if the source later changes.
            if kind == "original source" and captured is not None:
                text = path.read_text(encoding="utf-8")
                if captured not in text:
                    package, version = provider.split("@", 1)
                    return workspace / ".flowkit/packages" / package / version / name, "installed snapshot (captured text differs)"
            return path, kind
        except (FlowError, OSError, UnicodeError):
            return None, "source unavailable"
        finally:
            store.close()
    if file:
        local = Path(file)
        return (local, "original source") if local.is_file() else (None, "source unavailable")
    if not source:
        return None, "source unavailable"
    path = Path(resource)
    if path.is_absolute():
        return path, "original source"
    if resource == "flowkit/bundled/materials.md":
        return Path(__file__).with_name("bundled") / "materials.md", "original source"
    if resource == ".agents/skills/flowkit/SKILL.md":
        return workspace / resource, "exported snapshot"
    return None, "source unavailable"


def source_path(workspace, source, file):
    return source_location(workspace, source, file)[0]


def code(text):
    fence = "`" * (max((len(run) for run in re.findall(r"`+", text)), default=0) + 1)
    return f"{fence} {text} {fence}"


def previous_command(call, workspace):
    operation = call["operation"]
    prefix = ["flowkit", "--workspace", str(workspace)]
    if operation == "init":
        return shlex.join(["flowkit", "init", str(workspace)])
    if operation in {"guide", "operations", "schema"}:
        return shlex.join([*prefix, operation])
    arguments = json.dumps(load(call["args"]), ensure_ascii=False, default=str)
    return shlex.join([*prefix, "call", operation, "--args", arguments])


def fenced(text, indent, language):
    fence = "`" * max(3, max((len(run) + 1 for run in re.findall(r"`+", text)), default=0))
    yield f"{indent}{fence}{language}"
    yield from (indent + line for line in text.removesuffix("\n").split("\n"))
    yield indent + fence


def details(lines, indent, title, text, language, link=None, link_label="Open source file"):
    lines.extend([indent + "<details>", f"{indent}<summary>{escape(title)}</summary>", ""])
    lines.extend(fenced(text, indent, language))
    if link:
        lines.extend(["", f"{indent}[{link_label}]({link})"])
    lines.extend(["", indent + "</details>", ""])


def render(path, workspace, calls):
    children = defaultdict(list)
    known = {call["id"] for call in calls}
    for call in calls:
        parent = call["parent"]
        children[parent if parent in known else None].append(call)

    lines = ["# FlowKit instruction report", ""]
    pending = [(call, 0) for call in children[None]]
    while pending:
        call, depth = pending.pop()
        response = load(call["response"]) if call["response"] is not None else None
        status = "incomplete" if response is None else "ok" if response["ok"] else "error"
        operation = call["operation"]
        command = call["command"] or previous_command(call, workspace)
        multiline = "\n" in command
        label = code(operation if multiline else command)
        result = payload(response) if status == "ok" else {}
        if not call["command"]:
            label += " · reconstructed"
        if call["actor"] and not call["command"]:
            label += f" actor {code(call['actor'])}"
        indent = "  " * depth
        lines.extend([f"{indent}- {label} · {status}", ""])
        indent += "  "
        if multiline:
            lines.extend(fenced(command, indent, "bash"))
            lines.append("")
        details(lines, indent, "Input", call["args"], "yaml")
        if call["files"]:
            for name, content in load(call["files"]).items():
                details(lines, indent, f"Input file · {name}", content, "text")
        if status == "ok":
            for field, source, file, text in instruction_sections(
                    operation, result, rendered=isinstance(response.get("rendered_output"), str)):
                source = source if isinstance(source, str) else None
                file = file if isinstance(file, str) else None
                origin, source_kind = source_location(workspace, source, file, text)
                link = None
                if origin:
                    link = quote(os.path.relpath(origin, path.parent))
                    if source and not Path(source).is_absolute() and "#" in source:
                        link += "#" + quote(source.split("#", 1)[1])
                title = f"{field} · {source or file}" if source or file else field
                details(lines, indent, title, text, "text", link, "Open " + source_kind)
        if response is not None:
            rendered = response.get("rendered_output")
            details(lines, indent, "Output", rendered if isinstance(rendered, str) else call["response"],
                    "markdown" if isinstance(rendered, str) else "yaml")
        pending.extend((child, depth + 1) for child in reversed(children[call["id"]]))
    return "\n".join(lines) + "\n"


def write(path, workspace, calls):
    content = render(path, workspace, calls)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, prefix=".flowkit-", mode="w", encoding="utf-8", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(content)
            stream.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
