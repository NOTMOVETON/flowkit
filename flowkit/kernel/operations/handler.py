"""Run the Python file of an approved operation in a process of its own."""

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

from ..errors import KernelError
from ..schema import json_text

MAX_OUTPUT_BYTES = 1024 * 1024
SHOWN_DIAGNOSTICS_BYTES = 4096

# Isolated Python leaves out the folder of the script. Only the two approved places for imports are
# added, after the interpreter's own libraries.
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


class _Diagnostics:
    """What a handler wrote to standard error. Only the end is kept: a traceback has its cause there."""

    def __init__(self) -> None:
        self.size = 0
        self._tail = b""

    def add(self, chunk: bytes) -> None:
        """Take the next piece of the output."""
        self.size += len(chunk)
        self._tail = (self._tail + chunk)[-SHOWN_DIAGNOSTICS_BYTES:]

    def details(self) -> dict[str, object]:
        """Return the fields that tell the caller about it, none when nothing was written."""
        shown = self._tail.decode("utf-8", errors="replace").strip()
        cut = {"stderr_cut": f"The last {len(self._tail)} of {self.size} bytes."} if self.size > len(self._tail) else {}
        return {"stderr": shown, **cut} if shown else {}


def _exchange(process: subprocess.Popen, payload: bytes, timeout: float) -> bytes:
    """Read both pipes while writing the input, and apply the limits before keeping the output."""
    deadline = time.monotonic() + timeout
    output = bytearray()
    diagnostics = _Diagnostics()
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
                raise _timeout(timeout, diagnostics)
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
                        raise KernelError("invalid_proposal", "The answer of the operation is larger than 1 MiB.")
                    output.extend(chunk)
                else:
                    diagnostics.add(chunk)
                    if diagnostics.size > MAX_OUTPUT_BYTES:
                        raise KernelError("handler_failed", "The operation wrote more than 1 MiB of diagnostics.",
                                          **diagnostics.details())
    try:
        code = process.wait(timeout=max(0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired as exc:
        raise _timeout(timeout, diagnostics) from exc
    if code != 0:
        raise KernelError("handler_failed", f"The operation ended with the exit code {code}.", exit_code=code,
                          **diagnostics.details())
    return bytes(output)


def _timeout(seconds: float, diagnostics: _Diagnostics) -> KernelError:
    return KernelError("handler_timeout", f"The operation did not finish within {seconds:g} seconds.",
                       **diagnostics.details())


def run_handler(path: Path, root: Path, request: dict, timeout: float) -> dict:
    """Give a request to a handler as JSON and return its checked proposal.

    ``root`` is the folder of the extension. The proposal has ``result`` and maybe ``state`` with
    the new content of parts by name, and ``files`` with the paths of the files it wrote.
    """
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
                response = _exchange(process, payload, timeout)
            finally:
                if process.returncode is None:
                    # A handler can leave a descendant that holds an output pipe. Stop its group
                    # before the leader is reaped and its number may be used again.
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
    except OSError as exc:
        raise KernelError("handler_failed", "The operation could not be started.") from exc
    return _proposal(response)


def _proposal(response: bytes) -> dict:
    try:
        proposal = json.loads(response.decode("utf-8"), object_pairs_hook=_unique_mapping,
                              parse_constant=_finite_number, parse_float=_finite_number)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise KernelError("invalid_proposal", "An operation must print exactly one strict JSON object.") from exc
    if (not isinstance(proposal, dict) or proposal.keys() - {"result", "state", "files"}
            or not isinstance(proposal.get("result"), dict)):
        raise KernelError("invalid_proposal", "An operation must answer with result and, if it has changed them, "
                          "state and files.")
    state = proposal.get("state", {})
    if not isinstance(state, dict) or not all(isinstance(content, dict) for content in state.values()):
        raise KernelError("invalid_proposal", "The state in the answer of an operation must map parts to mappings.")
    files = proposal.get("files", [])
    if not isinstance(files, list) or not all(isinstance(path, str) for path in files):
        raise KernelError("invalid_proposal", "The files in the answer of an operation must be a list of paths.")
    return proposal
