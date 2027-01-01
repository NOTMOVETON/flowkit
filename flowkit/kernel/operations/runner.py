"""Start one operation in isolated Python, with a private child reaper where Linux supports it.

This file runs by its absolute path. It must not import FlowKit or add the package to the
extension's import path.
"""

from __future__ import annotations

import os


def _run(script: str) -> None:
    import runpy
    import sys

    # Isolated Python leaves out the script's folder. Keep the interpreter's own libraries first.
    sys.argv = [script]
    for directory in (os.path.dirname(script), os.getcwd()):
        if directory not in sys.path:
            sys.path.append(directory)
    runpy.run_path(script, run_name="__main__")


def _finish(control: int, handler: int) -> int | None:
    """Wait for FlowKit to drain the pipes, then for the handler. EOF cancels either wait."""
    import select

    if not os.read(control, 1):
        return None
    poll = select.poll()
    poll.register(control, select.POLLIN)
    pause = 1
    while True:
        pid, status = os.waitpid(handler, os.WNOHANG)
        if pid:
            return os.waitstatus_to_exitcode(status)
        if poll.poll(pause):
            return None
        pause = min(pause * 2, 50)


def _reap() -> None:
    """Collect each generation of this operation's children as the kernel reparents them."""
    import signal

    while True:
        with open("/proc/thread-self/children", "rb") as stream:
            children = [int(value) for value in stream.read().split()]
        if not children:
            return
        # The reaper is single-threaded and has not waited for these children yet. Their PIDs
        # cannot be reused until waitpid, even if they exit between the read and the signal.
        for child in children:
            os.kill(child, signal.SIGKILL)
        for child in children:
            os.waitpid(child, 0)


def _supervise(script: str, control: int) -> None:
    import ctypes
    import signal

    # A subreaper in the MCP server itself could adopt children of an unrelated concurrent call.
    # This interpreter serves one handler only, including descendants that change session.
    signal.signal(signal.SIGCHLD, signal.SIG_DFL)
    pr_set_child_subreaper = 36
    if ctypes.CDLL(None, use_errno=True).prctl(pr_set_child_subreaper, 1, 0, 0, 0) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))
    handler = os.fork()
    if handler == 0:
        os.close(control)
        # A handler may stop its entire process group. Its reaper must survive that cancellation.
        os.setpgid(0, 0)
        _run(script)
        return
    try:
        for fd in (0, 1, 2):
            os.close(fd)
        code = _finish(control, handler)
    finally:
        _reap()
    if code is not None:
        os.write(control, str(code).encode("ascii"))


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 3:
        _supervise(sys.argv[1], int(sys.argv[2]))
    else:
        _run(sys.argv[1])
