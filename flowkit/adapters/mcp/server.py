"""The MCP transport: JSON-RPC messages, one per line, over standard input and output."""

from __future__ import annotations

import json
from threading import Event, Lock, Thread
import time
from typing import Any, Callable, Mapping, TextIO

from flowkit import __version__

from ..common.agent import Services
from ..common.host import Host
from ..common.payload import InvalidPayload, read_object
from .calls import Caller, InvalidParams
from .tools import describe_tools

_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
_FINISH_SECONDS = 10
_INSTRUCTIONS = (
    "FlowKit keeps the methods, notes and state of a project. Use these tools to open the project, an instance or a "
    "skill and follow its instructions, to find, read, register and link notes, to keep the state of works, to hand "
    "assignments to subagents and to run operations of extensions. Start with flowkit_open. "
    "Texts of FlowKit name the commands as in a shell: `flowkit assignments.create` is flowkit_assignments_create.")


def _error(request: object, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request, "error": {"code": code, "message": message}}


class _Connection:
    """One client. Tool calls run in threads, because a waiting call must not hold up other agents."""

    def __init__(self, stdout: TextIO, host: Host, caller: Caller) -> None:
        self._stdout = stdout
        self._host = host
        self._caller = caller
        self._output = Lock()
        self._state = Lock()
        self._running: dict[object, tuple[Thread, Event]] = {}

    def receive(self, line: str) -> None:
        """Handle one line of input."""
        try:
            message = read_object(line)
        except InvalidPayload:
            return self._send(_error(None, -32700, "Parse error"))
        request, method = message.get("id"), message.get("method")
        if message.get("jsonrpc") != "2.0" or not isinstance(method, str) or (
                "id" in message and type(request) not in (int, str)):
            return self._send(_error(None, -32600, "Invalid Request"))
        params = message.get("params", {})
        if "id" not in message:
            return self._notified(method, params)
        if not isinstance(params, dict):
            return self._send(_error(request, -32602, "Invalid params"))
        if method == "tools/call":
            return self._start(request, params)
        self._send(self._answer(request, method, params))

    def finish(self, seconds: float) -> None:
        """Let running calls answer after the input ended, but not for longer than given."""
        deadline = time.monotonic() + seconds
        with self._state:
            threads = [thread for thread, _ in self._running.values()]
        for thread in threads:
            thread.join(max(0.0, deadline - time.monotonic()))

    def _answer(self, request: object, method: str, params: Mapping[str, Any]) -> dict[str, Any]:
        if method == "initialize":
            version = params.get("protocolVersion")
            result = {"protocolVersion": version if version in _VERSIONS else _VERSIONS[0],
                      "capabilities": {"tools": {"listChanged": False}},
                      "serverInfo": {"name": "flowkit", "version": __version__}, "instructions": _INSTRUCTIONS}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": describe_tools(self._host)}
        else:
            return _error(request, -32601, "Method not found")
        return {"jsonrpc": "2.0", "id": request, "result": result}

    def _notified(self, method: str, params: object) -> None:
        request = params.get("requestId") if isinstance(params, dict) else None
        if method == "notifications/cancelled" and isinstance(request, (int, str)):
            with self._state:
                running = self._running.get(request)
            if running is not None:
                running[1].set()

    def _start(self, request: object, params: Mapping[str, Any]) -> None:
        cancelled = Event()
        thread = Thread(target=self._call, args=(request, params, cancelled), daemon=True)
        with self._state:
            self._running[request] = thread, cancelled
        thread.start()

    def _call(self, request: object, params: Mapping[str, Any], cancelled: Event) -> None:
        with self._output:
            pass  # An answer this request may build on is being confirmed; see _send.
        confirm = None
        try:
            reply = self._caller.call(params, cancelled.is_set)
            message, confirm = {"jsonrpc": "2.0", "id": request, "result": reply.result}, reply.confirm
        except InvalidParams as exc:
            message = _error(request, -32602, str(exc))
        except Exception as exc:  # One broken call must not end the connection.
            message = _error(request, -32603, f"Internal error: {type(exc).__name__}")
        if not cancelled.is_set():
            self._send(message, confirm, cancelled)
        with self._state:
            self._running.pop(request, None)

    def _send(self, message: Mapping[str, Any], confirm: Callable[[], None] | None = None,
              cancelled: Event | None = None) -> None:
        """Write a message. The confirmation belongs to the same step: the next call waits for it.

        A client ignores the answer to a request that it cancelled meanwhile, so that one is not confirmed.
        """
        line = json.dumps(message, allow_nan=False) + "\n"
        with self._output:
            try:
                self._stdout.write(line)
                self._stdout.flush()
            except (OSError, ValueError):
                return  # The client is gone, so nothing was delivered.
            if confirm is not None and not (cancelled is not None and cancelled.is_set()):
                confirm()


def serve(host: Host, services: Services, environ: Mapping[str, str], stdin: TextIO, stdout: TextIO) -> int:
    """Serve one client until it closes the input."""
    connection = _Connection(stdout, host, Caller(host, services, environ))
    for line in stdin:
        if line.strip():
            connection.receive(line)
    connection.finish(_FINISH_SECONDS)
    return 0
