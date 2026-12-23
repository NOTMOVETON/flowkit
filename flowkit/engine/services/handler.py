"""Run the fixed Python entry point of a trusted installed package."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import time

from ..model import EngineError
from ..validation import json_text

TIMEOUT_SECONDS = 10
MAX_OUTPUT_BYTES = 1024 * 1024

# Isolated Python omits the script directory. Explicitly add only the two
# approved import locations after the interpreter's own libraries.
_RUN_SCRIPT = """\
import os
import runpy
import sys

sys.argv = sys.argv[1:]
for directory in (os.path.dirname(sys.argv[0]), os.getcwd()):
    if directory not in sys.path:
        sys.path.append(directory)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def _unique_mapping(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key: {key}")
        result[key] = value
    return result


def _finite_number(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("non-finite JSON number")
    return value


def _exchange(process: subprocess.Popen, payload: bytes) -> bytes:
    """Drain both pipes while writing input, enforcing limits before buffering."""
    deadline = time.monotonic() + TIMEOUT_SECONDS
    output = bytearray()
    diagnostics_size = 0
    offset = 0
    with selectors.DefaultSelector() as selector:
        for stream, event in ((process.stdin, selectors.EVENT_WRITE),
                              (process.stdout, selectors.EVENT_READ),
                              (process.stderr, selectors.EVENT_READ)):
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, event)
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise EngineError("handler_timeout", "Operation handler exceeded its time limit")
            for key, event in selector.select(remaining):
                stream = key.fileobj
                if event == selectors.EVENT_WRITE:
                    try:
                        offset += os.write(stream.fileno(), payload[offset:offset + 65536])
                    except BrokenPipeError:
                        offset = len(payload)
                    except BlockingIOError:
                        continue
                    if offset == len(payload):
                        selector.unregister(stream)
                        stream.close()
                    continue
                try:
                    chunk = os.read(stream.fileno(), 65536)
                except BlockingIOError:
                    continue
                if not chunk:
                    selector.unregister(stream)
                    stream.close()
                elif stream is process.stdout:
                    if len(output) + len(chunk) > MAX_OUTPUT_BYTES:
                        raise EngineError("invalid_proposal", "Handler response exceeded its size limit")
                    output.extend(chunk)
                else:
                    diagnostics_size += len(chunk)
                    if diagnostics_size > MAX_OUTPUT_BYTES:
                        raise EngineError("handler_failed", "Handler diagnostics exceeded their size limit")
    try:
        code = process.wait(timeout=max(0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired as exc:
        raise EngineError("handler_timeout", "Operation handler exceeded its time limit") from exc
    if code != 0:
        raise EngineError("handler_failed", "Operation handler exited unsuccessfully", exit_code=code)
    return bytes(output)


def run_handler(path: Path, root: Path, request: dict) -> dict:
    payload = json_text(request).encode("utf-8")
    try:
        with subprocess.Popen(
            [sys.executable, "-I", "-B", "-X", "utf8", "-c", _RUN_SCRIPT, str(path)],
            cwd=root,
            env={},
            start_new_session=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as process:
            try:
                response = _exchange(process, payload)
            finally:
                if process.returncode is None:
                    # A handler can leave a descendant holding an output pipe.
                    # Stop its group before reaping the leader and releasing its PID.
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
    except OSError as exc:
        raise EngineError("handler_failed", "Could not execute operation handler") from exc
    try:
        proposal = json.loads(response.decode("utf-8"), object_pairs_hook=_unique_mapping,
                              parse_constant=_finite_number, parse_float=_finite_number)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise EngineError("invalid_proposal", "Operation handler must return one strict JSON object") from exc
    if (not isinstance(proposal, dict) or set(proposal) - {"result", "state"}
            or not isinstance(proposal.get("result"), dict)
            or ("state" in proposal and not isinstance(proposal["state"], dict))):
        raise EngineError("invalid_proposal", "Expected a result mapping and an optional state mapping")
    return proposal
