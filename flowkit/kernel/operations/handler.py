"""Run the Python file of an approved operation in a process of its own."""

from __future__ import annotations

from contextlib import ExitStack
import json
import math
import os
from pathlib import Path
import selectors
import signal
import socket
import subprocess
import sys
import time
from typing import Any

from ..errors import KernelError
from ..schema import json_text
from ..secrets.api import Delivery, Mask, texts_in

MAX_OUTPUT_BYTES = 1024 * 1024
SHOWN_DIAGNOSTICS_BYTES = 4096

_RUNNER = Path(__file__).with_name("runner.py")
_SUBREAPER = sys.platform == "linux" and Path("/proc/thread-self/children").is_file()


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
    """What a handler wrote to standard error. Only the end is shown: a traceback has its cause there."""

    def __init__(self, mask: Mask) -> None:
        self._mask = mask
        self._written = bytearray()

    @property
    def size(self) -> int:
        """How many bytes there are."""
        return len(self._written)

    def add(self, chunk: bytes) -> None:
        """Take the next piece of the output."""
        self._written += chunk

    def details(self, *, complete: bool = True) -> dict[str, object]:
        """Return the fields that tell the caller about it, none when nothing was written.

        Secrets are masked before the end is cut off, because half of one would not be recognized.
        """
        text = self._mask.text(self._written.decode("utf-8", errors="replace"), complete=complete).encode("utf-8")
        tail = text[-SHOWN_DIAGNOSTICS_BYTES:]
        shown = tail.decode("utf-8", errors="replace").strip()
        cut = {"stderr_cut": f"The last {len(tail)} of {len(text)} bytes."} if len(text) > len(tail) else {}
        return {"stderr": shown, **cut} if shown else {}


def _exchange(process: subprocess.Popen, payload: bytes, timeout: float, mask: Mask,
              control: socket.socket | None) -> tuple[bytes, _Diagnostics]:
    """Read both pipes while writing the input until the process has ended, and apply the limits before keeping the
    output."""
    deadline = time.monotonic() + timeout
    output = bytearray()
    diagnostics = _Diagnostics(mask)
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
                                          **diagnostics.details(complete=False))
    if control is not None:
        control.sendall(b"1")  # All pipes closed. The handler itself may still be running.
    if not _ended(process, deadline):
        raise _timeout(timeout, diagnostics)
    return bytes(output), diagnostics


def _ended(process: subprocess.Popen, deadline: float) -> bool:
    """Wait for the end of a process, but leave it unreaped where possible: that keeps the number of its group."""
    if not hasattr(os, "waitid"):  # Python on macOS has it only since 3.13.
        try:
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            return False
        return True
    pause = 0.0005
    try:
        while os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOWAIT | os.WNOHANG) is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            pause = min(2 * pause, remaining, 0.05)
            time.sleep(pause)
    except ChildProcessError:
        pass  # Whoever started FlowKit ignores SIGCHLD, so the system has reaped it already.
    return True


def _stop_group(leader: int) -> None:
    """End every process that a handler started and that did not leave its group."""
    try:
        os.killpg(leader, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass  # Nobody is left; macOS says so with the second one while the leader is unreaped.


def _timeout(seconds: float, diagnostics: _Diagnostics) -> KernelError:
    return KernelError("handler_timeout", f"The operation did not finish within {seconds:g} seconds.",
                       **diagnostics.details(complete=False))


def run_handler(path: Path, root: Path, request: dict[str, Any], timeout: float,
                secrets: Delivery = Delivery()) -> dict:
    """Give a request to a handler as JSON and return its checked proposal.

    Processes that the handler started and left behind end with it. ``root`` is the folder of the extension. The
    proposal has ``result`` and maybe ``state`` with
    the new content of parts by name, and ``files`` with the paths of the files it wrote. ``secrets`` are the
    only variables in the environment of the process, and their texts are masked in all that comes back.
    """
    payload = json_text(request).encode("utf-8")
    try:
        command = [sys.executable, "-I", "-B", "-X", "utf8", str(_RUNNER), str(path)]
        with ExitStack() as stack:
            control, peer = None, None
            if _SUBREAPER:
                control, peer = socket.socketpair()
                stack.enter_context(control)
                stack.enter_context(peer)
                command.append(str(peer.fileno()))
            process = stack.enter_context(subprocess.Popen(
                command, cwd=root, env=dict(secrets.environment), start_new_session=True,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                pass_fds=(peer.fileno(),) if peer else (),
            ))
            if peer:
                peer.close()
            try:
                response, diagnostics = _exchange(process, payload, timeout, secrets.mask, control)
                if control is not None:
                    # The reaper has exited. The handler's own status survives even ignored SIGCHLD.
                    status = control.recv(8, socket.MSG_WAITALL)
                    if not status:
                        raise KernelError("handler_failed", "The operation supervisor stopped unexpectedly.",
                                          **diagnostics.details())
                    code = int(status)
            finally:
                if control is not None:
                    control.close()  # Abort before waiting on any exceptional path.
                else:
                    _stop_group(process.pid)
            if control is None:
                code = process.wait()
    except OSError as exc:
        raise KernelError("handler_failed", "The operation could not be started.") from exc
    if code != 0:
        raise KernelError("handler_failed", f"The operation ended with the exit code {code}.", exit_code=code,
                          **diagnostics.details())
    proposal = _proposal(response)
    # Texts of the state that the operation was given are not from it, even if they look like a secret.
    known = texts_in(request.get("state", {}))
    return {key: secrets.mask.value(content, known if key == "state" else frozenset())
            for key, content in proposal.items()}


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
