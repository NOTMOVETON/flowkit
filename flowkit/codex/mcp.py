"""Local newline-delimited MCP transport for the engine's agent operations."""

import copy
import json
from pathlib import Path
from typing import Callable, TextIO
from uuid import uuid4

from flowkit import __version__
from flowkit.engine import api

from . import bootstrap, registry


_PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
_PROJECT_SCHEMA = {
    "type": "string",
    "description": "Absolute path to an activated FlowKit project, for explicit binding.",
}
# Opening instructions may record delivery metadata, but does not mutate project content.
_READ_ONLY_OPERATIONS = {
    "open", "brief", "search", "state", "notes.read", "assignments.get",
    "assignments.resume", "assignments.attachment",
}
_READ_ONLY_ANNOTATIONS = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
_ADMIN_OPERATIONS = {
    "acknowledge", "init", "validate", "install", "list", "select", "trust", "revoke",
    "allow-path", "revoke-path", "activate", "deactivate", "status",
}


class _InvalidParams(ValueError):
    pass


def _public_operations() -> dict[str, str]:
    return {
        f"flowkit_{operation.replace('.', '_')}": operation
        for operation in api.TOOLS
        if operation not in _ADMIN_OPERATIONS
        and not operation.startswith(("admin.", "internal.", "_"))
    }


def _tools() -> list[dict]:
    identity = {
        "name": "flowkit_identity",
        "description": "Identify the acting agent thread and its current project binding.",
        "annotations": _READ_ONLY_ANNOTATIONS.copy(),
        "inputSchema": {
            "type": "object",
            "properties": {"project": _PROJECT_SCHEMA},
            "additionalProperties": False,
        },
    }
    tools = [identity]
    for name, operation in _public_operations().items():
        tool = copy.deepcopy(api.TOOLS[operation])
        tool["name"] = name
        if operation in _READ_ONLY_OPERATIONS:
            tool["annotations"] = _READ_ONLY_ANNOTATIONS.copy()
        tool["inputSchema"].setdefault("properties", {})["project"] = _PROJECT_SCHEMA
        tools.append(tool)
    return tools


def _failure(code: str, message: str) -> dict:
    return {"ok": False, "error": {"code": code, "message": message, "details": {}}}


def _tool_result(result: dict, *, context: bool = False) -> dict:
    content = result.get("text") if context else None
    if not isinstance(content, str):
        content = json.dumps(result, indent=2, ensure_ascii=False)
    return {
        "content": [{"type": "text", "text": content}],
        "structuredContent": result,
        "isError": result.get("ok") is not True,
    }


def _thread(params: dict, fallback: str) -> str:
    metadata = params.get("_meta", {})
    if not isinstance(metadata, dict):
        raise _InvalidParams("_meta must be an object.")
    if "threadId" not in metadata:
        return fallback
    thread = metadata["threadId"]
    if not registry.valid_thread(thread):
        raise _InvalidParams("_meta.threadId must be a valid session key.")
    return thread


def _binding(thread: str, explicit_project: object) -> tuple[Path | None, dict | None]:
    try:
        root = registry.lookup(thread)
        if explicit_project is None:
            return root, None
        if not isinstance(explicit_project, str) or not Path(explicit_project).is_absolute():
            return None, _failure("invalid_project", "Supply an absolute path to an activated project.")
        requested_root = registry.resolve(Path(explicit_project))
        if requested_root is None:
            return None, _failure("inactive_project", "Activate the requested FlowKit project first.")
        if root is not None and requested_root != root:
            return None, _failure("project_mismatch", "This agent thread is already bound to another project.")
        registry.bind(thread, requested_root, replace=False)
        return requested_root, None
    except ValueError:
        return None, _failure("invalid_project", "Check project activation and whether this thread is already bound to another project.")


def _call_tool(params: dict, thread: str) -> tuple[dict, Callable[[], None] | None]:
    name = params.get("name")
    arguments = params.get("arguments", {})
    if not isinstance(name, str) or not isinstance(arguments, dict):
        raise _InvalidParams("Provide a tool name and an arguments object.")
    operation = _public_operations().get(name)
    if operation is None and name != "flowkit_identity":
        raise _InvalidParams("Unknown FlowKit tool.")
    arguments = arguments.copy()
    if "project" in arguments and not isinstance(arguments["project"], str):
        return _tool_result(_failure("invalid_project", "Supply an absolute project path.")), None
    explicit_project = arguments.pop("project", None)
    if name == "flowkit_identity" and arguments:
        raise _InvalidParams("Unknown identity arguments.")
    root, error = _binding(thread, explicit_project)
    if error is not None:
        return _tool_result(error), None
    if name == "flowkit_identity":
        result = {"ok": True, "session": thread}
        if root is not None:
            result["project"] = str(root)
        return _tool_result(result), None
    if root is None:
        return _tool_result(_failure(
            "project_required", "Supply the absolute path of an activated FlowKit project."
        )), None
    result, confirmation = bootstrap.call(root, thread, operation, arguments)
    response = _tool_result(result, context=operation in {"open", "brief"})
    return response, confirmation if result.get("ok") is True else None


def _error(request_id: object, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _request(message: object, fallback: str) -> tuple[dict | None, Callable[[], None] | None]:
    if not isinstance(message, dict):
        return _error(None, -32600, "Invalid Request"), None
    request_id = message.get("id")
    if "id" in message and type(request_id) not in (int, str):
        return _error(None, -32600, "Invalid Request"), None
    method = message.get("method")
    if message.get("jsonrpc") != "2.0" or not isinstance(method, str):
        return _error(request_id, -32600, "Invalid Request"), None
    if "id" not in message:
        # A notification has no response to deliver or acknowledge.
        return None, None
    params = message.get("params", {})
    if not isinstance(params, dict):
        return _error(request_id, -32602, "Invalid params"), None
    confirmation = None
    try:
        if method == "initialize":
            version = params.get("protocolVersion")
            if not isinstance(version, str):
                raise _InvalidParams("Provide a protocolVersion string.")
            result = {
                "protocolVersion": version if version in _PROTOCOL_VERSIONS else _PROTOCOL_VERSIONS[0],
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "flowkit", "version": __version__},
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": _tools()}
        elif method == "tools/call":
            result, confirmation = _call_tool(params, _thread(params, fallback))
        else:
            return _error(request_id, -32601, "Method not found"), None
    except _InvalidParams as exc:
        return _error(request_id, -32602, str(exc)), None
    except Exception:
        return _error(request_id, -32603, "Internal server error"), None
    return {"jsonrpc": "2.0", "id": request_id, "result": result}, confirmation


def serve(stdin: TextIO, stdout: TextIO) -> int:
    """Serve one isolated connection, confirming engine deliveries after output."""
    fallback = f"mcp-{uuid4().hex}"
    try:
        for line in stdin:
            try:
                message = bootstrap.read_payload(line)
            except (ValueError, RecursionError):
                response, confirmation = _error(None, -32700, "Parse error"), None
            else:
                response, confirmation = _request(message, fallback)
            if response is None:
                continue
            try:
                output = json.dumps(response, allow_nan=False) + "\n"
            except (ValueError, TypeError, RecursionError):
                output = json.dumps(_error(response.get("id"), -32603, "Internal server error")) + "\n"
                confirmation = None
            if stdout.write(output) != len(output):
                return 1
            stdout.flush()
            if confirmation is not None:
                confirmation()
    except Exception:
        return 1
    return 0
