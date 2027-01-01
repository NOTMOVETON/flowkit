"""Run each example CLI in a fork of a single, preloaded test process.

The inherited socket carries the working directory, standard streams and a private
socket for each caller. The private socket carries that caller's request and exit
status, so concurrent bash commands cannot mix their requests.
"""

from __future__ import annotations

from contextlib import contextmanager, suppress
import json
import os
import selectors
import signal
import socket
import sys
from types import ModuleType
from typing import TYPE_CHECKING, Iterator, NamedTuple

if TYPE_CHECKING:
    from pathlib import Path


WORKER_FD = "_FLOWKIT_DOCS_WORKER_FD"


class _Invocation(NamedTuple):
    argv: list[str]
    environ: dict[str, str]
    group: int
    umask: int


@contextmanager
def worker(folder: Path, repository: Path, program: str) -> Iterator[int]:
    """Start an isolated worker and yield the socket descriptor to pass to bash."""
    import subprocess

    client, server = socket.socketpair()
    with client, server:
        process = subprocess.Popen(
            [sys.executable, __file__, str(server.fileno()), str(repository), program],
            cwd=folder, pass_fds=(server.fileno(),), stdin=subprocess.DEVNULL,
            env={"HOME": str(folder), "FLOWKIT_HOME": str(folder), "LANG": "C.UTF-8"},
        )
        server.close()
        try:
            yield client.fileno()
        finally:
            with suppress(OSError):
                client.shutdown(socket.SHUT_WR)
            try:
                status = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                raise
            if status:
                raise RuntimeError(f"Documentation CLI worker exited with status {status}")


def launch() -> None:
    """Pass the shell's invocation to the worker or exec the ordinary launcher."""
    descriptor, _, session = os.environ.pop(WORKER_FD, "").partition(":")
    if descriptor.isdecimal() and session == str(os.getsid(0)) and _can_fork():
        requests = _worker_socket(int(descriptor))
        if requests is not None:
            with requests:
                try:
                    folder = os.open(".", os.O_RDONLY)
                except OSError:
                    pass
                else:
                    try:
                        _ask(requests, folder)
                    finally:
                        os.close(folder)
    os.execv(sys.executable, [sys.executable, *sys.argv])


def _worker_socket(descriptor: int) -> socket.socket | None:
    # A nested subprocess can close or reuse the inherited descriptor.
    try:
        requests = socket.fromfd(descriptor, socket.AF_UNIX, socket.SOCK_STREAM)
    except OSError:
        return None
    try:
        if requests.getpeername() == "":
            return requests
    except OSError:
        pass
    requests.close()
    return None


def _can_fork() -> bool:
    # Foreground programs and terminals use the shell's process for job control.
    # Let an independent interpreter handle changes to Python startup and locale.
    return ("run" not in sys.argv[1:]
            and not any(os.isatty(number) for number in range(3))
            and os.environ.get("LANG") == "C.UTF-8"
            and all((sys.stdin, sys.stdout, sys.stderr))
            and not any(name.startswith(("PYTHON", "LC_", "LD_", "DYLD_")) for name in os.environ))


def _ask(requests: socket.socket, folder: int) -> None:
    client, answer = socket.socketpair()
    with client, answer:
        socket.send_fds(requests, [b"\0"], [answer.fileno(), folder, 0, 1, 2])
        answer.close()
        mask = os.umask(0)
        os.umask(mask)
        request = _Invocation(sys.argv, dict(os.environ), os.getpgrp(), mask)
        client.sendall(json.dumps(request).encode("ascii") + b"\n")
        with client.makefile("rb") as stream:
            result = stream.readline()
        if not result:
            raise RuntimeError("Documentation CLI worker closed without an exit status")
        status = int(result)
    if status < 0:
        number = -status
        if number not in (signal.SIGKILL, signal.SIGSTOP):
            signal.signal(number, signal.SIG_DFL)
        os.kill(os.getpid(), number)
    raise SystemExit(status)


def _child_exited(_number: int, _frame: object) -> None:
    """Let SIGCHLD wake the selector without interrupting process bookkeeping."""


def _serve(requests: socket.socket) -> tuple[_Invocation, list[int]] | None:
    reply_by_pid: dict[int, socket.socket | None] = {}
    notice, wake = os.pipe()
    os.set_blocking(wake, False)
    signal.set_wakeup_fd(wake)
    signal.signal(signal.SIGCHLD, _child_exited)
    try:
        with selectors.DefaultSelector() as ready:
            ready.register(requests, selectors.EVENT_READ)
            ready.register(notice, selectors.EVENT_READ)
            while True:
                for key, _events in ready.select():
                    if key.fileobj == notice:
                        os.read(notice, 4096)
                        _reap(ready, reply_by_pid)
                    elif key.fileobj == requests:
                        marker, descriptors, _flags, _address = socket.recv_fds(requests, 1, 5)
                        if not marker:
                            return None
                        if len(descriptors) != 5:
                            raise RuntimeError("Documentation CLI request is missing descriptors")
                        with socket.socket(fileno=descriptors[0]) as answer, answer.makefile("rb") as stream:
                            encoded = stream.readline()
                            if encoded:
                                pid = os.fork()
                                if pid == 0:
                                    for reply in reply_by_pid.values():
                                        if reply is not None:
                                            reply.close()
                                    reply_by_pid.clear()
                                    return _Invocation(*json.loads(encoded)), descriptors[1:]
                                reply = answer.dup()
                                reply_by_pid[pid] = reply
                                ready.register(reply, selectors.EVENT_READ, pid)
                            for descriptor in descriptors[1:]:
                                os.close(descriptor)
                    elif key.fileobj is reply_by_pid.get(key.data):
                        # A shell can terminate the launcher before the CLI returns.
                        reply = key.fileobj
                        reply_by_pid[key.data] = None
                        ready.unregister(reply)
                        reply.close()
                        with suppress(ProcessLookupError):
                            os.kill(key.data, signal.SIGKILL)
    finally:
        signal.set_wakeup_fd(-1)
        signal.signal(signal.SIGCHLD, signal.SIG_DFL)
        os.close(notice)
        os.close(wake)
        for pid, reply in reply_by_pid.items():
            if reply is not None:
                reply.close()
            with suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)


def _reap(ready: selectors.BaseSelector, reply_by_pid: dict[int, socket.socket | None]) -> None:
    while True:
        try:
            pid, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        if not pid:
            return
        reply = reply_by_pid.pop(pid, None)
        if reply is not None:
            ready.unregister(reply)
            with reply:
                try:
                    reply.sendall(f"{os.waitstatus_to_exitcode(status)}\n".encode("ascii"))
                except (BrokenPipeError, ConnectionResetError):
                    pass  # The launcher has already gone away.


def _run_cli(program: str, request: _Invocation, descriptors: list[int]) -> None:
    argv, environ, group, mask = request
    folder, *streams = descriptors
    os.fchdir(folder)
    os.close(folder)
    os.setpgid(0, group)
    os.umask(mask)
    os.environ.clear()
    os.environ.update(environ)
    sys.argv = argv
    sys.orig_argv = [sys.executable, *argv]
    sys.path[0] = os.path.dirname(argv[0])
    for number, (descriptor, name, mode) in enumerate(zip(
        streams, ("stdin", "stdout", "stderr"), ("r", "w", "w")
    )):
        os.dup2(descriptor, number)
        os.close(descriptor)
        original = getattr(sys, name)
        stream = os.fdopen(number, mode, buffering=1 if number == 2 else -1,
                           encoding=original.encoding, errors=original.errors, newline="\n", closefd=False)
        setattr(sys, name, stream)
        setattr(sys, f"__{name}__", stream)
    main = ModuleType("__main__")
    main.__file__ = argv[0]
    sys.modules["__main__"] = main
    exec(compile(program, argv[0], "exec"), main.__dict__)


def _main() -> None:
    from importlib import import_module

    descriptor, repository, program = sys.argv[1:]
    sys.path.insert(0, repository)
    import_module("flowkit.adapters.cli")
    sys.path.pop(0)
    with socket.socket(fileno=int(descriptor)) as requests:
        invocation = _serve(requests)
    if invocation is not None:
        _run_cli(program, *invocation)


if __name__ == "__main__":
    _main()
