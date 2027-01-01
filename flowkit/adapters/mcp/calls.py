"""Run one tool call for the agent that made it, in the project that agent works in."""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Mapping
from uuid import uuid4

from flowkit.kernel import api

from ..common.agent import Agent, Services
from ..common.bindings import Binding
from ..common.host import Host
from ..common.projects import find_root, is_approved
from ..common.render import error_text, result_text
from ..common.sessions import (
    PLUGIN_VERSION_ENV, SESSION_ARGUMENT, SessionInfo, host_session, valid_key, with_plugin_version,
)
from .tools import PROJECT_ARGUMENT, agent_tools, longest_call


# The argument that limits the time of a command which may take longer than a host waits.
_LIMITED: Mapping[str, str] = MappingProxyType({"wait": "timeout", "index": "seconds"})


class InvalidParams(ValueError):
    """The request does not have the form of a tool call."""


@dataclass(frozen=True)
class Reply:
    """A tool result. ``confirm`` is called once it was written."""

    result: dict[str, Any]
    confirm: Callable[[], None] | None = None


def _failed(code: str, message: str, **details: Any) -> api.KernelError:
    return api.KernelError(code, message, **details)


class Caller:
    """Serves the calls of one connection."""

    def __init__(self, host: Host, services: Services, environ: Mapping[str, str]) -> None:
        self._host = host
        self._services = services
        self._folder = host.process_folder(environ)
        self._process_key = host.process_key(environ)
        self._plugin_version = environ.get(PLUGIN_VERSION_ENV)
        # Without any identity the connection itself is the conversation.
        self._fallback = self._process_key or environ.get("FLOWKIT_SESSION") or f"mcp:{uuid4().hex}"

    def call(self, params: Mapping[str, Any], cancelled: Callable[[], bool] | None = None) -> Reply:
        """Run the tool named by ``tools/call`` parameters. ``cancelled`` tells whether the client gave it up."""
        name, given, meta = params.get("name"), params.get("arguments") or {}, params.get("_meta") or {}
        if not isinstance(name, str) or not isinstance(given, dict) or not isinstance(meta, dict):
            raise InvalidParams("Give a tool name and an object of arguments.")
        command = agent_tools().get(name)
        if command is None:
            raise InvalidParams(f"Unknown tool: {name}")
        args = dict(given)
        session, project = args.pop(SESSION_ARGUMENT, None), args.pop(PROJECT_ARGUMENT, None)
        try:
            host_key = self._host.call_key(meta)
            key = self._key(host_key, session)
            binding = self._services.bindings.find(key)
            root = self._root(key, command, project, binding)
        except api.KernelError as exc:
            return Reply(_content(error_text(exc.as_dict()), failed=True))
        info = self._feedback_session(key, host_key, binding) if command.name == "feedback.add" else None
        agent = Agent(self._services.dispatch, key, root, cancelled, info)
        answer = agent.answer(command.name, self._completed(command, binding, args))
        if not answer.result["ok"]:
            return Reply(_content(error_text(answer.result["error"]), failed=True))
        return Reply(_content(result_text(answer.result)), answer.confirm)

    def _key(self, host_key: str | None, given: object) -> str:
        """The host knows its agents best, then the agent itself, then the process that serves it."""
        key = host_key or (self._fallback if given is None else given)
        if not valid_key(key):
            raise _failed("invalid_session", f"{SESSION_ARGUMENT} must be 1 to 256 visible characters.")
        return key  # type: ignore[return-value]

    def _root(self, key: str, command: api.Command, given: object, binding: Binding | None) -> Path | None:
        """Choose the project and bind the session to it, so that it never sees texts of another one."""
        if given is None:
            root = binding.root if binding else find_root(self._folder)
        else:
            root = self._named(given)
            if binding and binding.root != root:
                raise _failed("project_mismatch", f"This session works in the project {binding.root} and cannot use "
                              "another one.", project=str(binding.root))
        if root is None and command.project == "required":
            raise _failed("project_required", f"Give the absolute path of the project in {PROJECT_ARGUMENT}.")
        if root is not None and binding is None and is_approved(self._services.dispatch, root):
            self._services.bindings.save(key, Binding(root))
        return root

    @staticmethod
    def _named(given: object) -> Path:
        if not isinstance(given, str) or "\0" in given or not Path(given).is_absolute():
            raise _failed("invalid_path", f"{PROJECT_ARGUMENT} must be an absolute path.", path=given)
        root = find_root(Path(given))
        if root is None:
            raise _failed("project_not_found", "There is no flowkit.yaml in this folder or above it.", path=given)
        return root

    def _feedback_session(self, key: str, host_key: str | None, binding: Binding | None) -> SessionInfo:
        """Use the host's session binding and the version of the plugin serving the call."""
        identifier = key.partition(":")[2] if key == (host_key or self._process_key) else None
        fallback = host_session(self._host.name, identifier)
        return with_plugin_version({**fallback, **(binding.session_info if binding else {})}, self._plugin_version)

    def _completed(self, command: api.Command, binding: Binding | None, args: dict[str, Any]) -> dict[str, Any]:
        """Fill in what the wrapper knows better than the agent."""
        if command.name == "open" and "cwd" not in args and binding and binding.cwd:
            args["cwd"] = binding.cwd
        longest, limited = longest_call(self._host), _LIMITED.get(command.name)
        if limited is not None and longest is not None:
            wanted = args.get(limited, command.arguments["properties"][limited].get("default", math.inf))
            if isinstance(wanted, (int, float)) and wanted > longest:
                args[limited] = longest  # The answer says that something is left, and the agent calls again.
        return args


def _content(text: str, *, failed: bool = False) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": failed}
