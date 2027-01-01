"""The process of a handler: its environment, the protocol and the limits."""

import os
from pathlib import Path
import signal
import time

import pytest
from kernel_operations import HANDLER

from flowkit.kernel.errors import KernelError
from flowkit.kernel.operations import handler
from flowkit.kernel.operations.handler import run_handler


@pytest.fixture
def run(tmp_path):
    def start(code: str, request: dict, timeout: float = 10) -> dict:
        script = tmp_path / "handler.py"
        script.write_text(code, encoding="utf-8")
        return run_handler(script, tmp_path, request, timeout)
    return start


def refused(run, code, request, timeout=10.0):
    with pytest.raises(KernelError) as caught:
        run(code, request, timeout)
    return caught.value


@pytest.mark.parametrize(("done", "code"), [
    ("timeout", "handler_timeout"), ("oversized", "invalid_proposal"), ("noisy", "handler_failed"),
    ("duplicate", "invalid_proposal"), ("nonfinite", "invalid_proposal"), ("exit", "handler_failed"),
    ("malformed", "invalid_proposal"),
])
def test_a_broken_protocol_is_refused(run, done, code):
    error = refused(run, HANDLER, {"inputs": {"done": done}, "state": {}}, 0.4 if done == "timeout" else 10)
    assert error.code == code
    if done == "exit":
        assert error.details == {"exit_code": 2, "stderr": "internal diagnostic"}
    if done == "noisy":
        assert error.details["stderr"] == "x" * 4096 and error.details["stderr_cut"].startswith("The last 4096 of ")


def test_a_failure_shows_the_end_of_what_was_printed(run):
    code = "import sys\nprint('старт ' * 2000, file=sys.stderr, flush=True)\nraise RuntimeError('no source')\n"
    details = refused(run, code, {}).details
    assert details["stderr"].endswith("RuntimeError: no source") and len(details["stderr"].encode()) <= 4100
    assert details["exit_code"] == 1 and "stderr_cut" in details
    late = "import sys, time\nprint('waiting', file=sys.stderr, flush=True)\ntime.sleep(5)\n"
    assert refused(run, late, {}, 1).details == {"stderr": "waiting"}
    assert refused(run, "raise SystemExit(3)", {}).details == {"exit_code": 3}


def test_an_answer_keeps_what_it_was_given(run):
    response = run(HANDLER, {"inputs": {"done": "Готово"}, "state": {"progress": {"unrelated": True}}})
    assert response == {"result": {"done": "Готово"}, "state": {"progress": {"unrelated": True, "done": "Готово"}}}


def test_the_process_group_fallback_limits_a_child_that_holds_a_pipe(run, monkeypatch):
    monkeypatch.setattr(handler, "_SUBREAPER", False)
    groups = []
    killpg = os.killpg

    def stop(group, sig):
        assert group != os.getpgrp()
        groups.append(sig)
        killpg(group, sig)

    monkeypatch.setattr(os, "killpg", stop)
    code = "import os, time\nif os.fork() == 0:\n    time.sleep(5)\nos._exit(0)\n"
    assert refused(run, code, {}, 0.4).code == "handler_timeout"
    assert groups == [signal.SIGKILL]


def test_an_answer_counts_when_the_system_reaps_children_itself(run):
    before = signal.signal(signal.SIGCHLD, signal.SIG_IGN)
    try:
        assert run("print('{\"result\": {}}')", {}) == {"result": {}}
    finally:
        signal.signal(signal.SIGCHLD, before)


@pytest.mark.parametrize("ending", ["", "sys.exit(3)"])
def test_a_child_left_behind_ends_with_the_operation(run, tmp_path, ending):
    code = """
import json, os, sys, time
ready, started = os.pipe()
child = os.fork()
if child == 0:
    for stream in range(3):
        os.close(stream)
    os.write(started, b"x")
    time.sleep(60)
    os._exit(0)
os.read(ready, 1)
print(json.dumps({"result": {"child": child}}), flush=True)
open("child", "w").write(str(child))
""" + ending
    if ending:
        assert refused(run, code, {}).details == {"exit_code": 3}
    else:
        assert run(code, {})["result"]["child"]
    child, deadline = int((tmp_path / "child").read_text()), time.monotonic() + 5
    while _alive(child) and time.monotonic() < deadline:
        time.sleep(0.01)
    assert not _alive(child)


def _alive(process: int) -> bool:
    """Tell whether a process runs. An orphan that nobody has reaped yet does not."""
    try:
        os.kill(process, 0)
        return "\nState:\tZ" not in Path(f"/proc/{process}/status").read_text()
    except (ProcessLookupError, FileNotFoundError):
        return False


def test_the_process_is_isolated(run, tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    monkeypatch.setenv("SECRET", "x")
    code = """
import json, os, sys
assert sys.flags.isolated and sys.dont_write_bytecode and sys.flags.utf8_mode
print(json.dumps({"result": {"cwd": os.getcwd(), "secret": os.environ.get("SECRET"), "argv": len(sys.argv)}}))
"""
    assert run(code, {})["result"] == {"cwd": str(tmp_path), "secret": None, "argv": 1}


@pytest.mark.skipif(not handler._SUBREAPER, reason="Linux with a process tree")
@pytest.mark.parametrize(("ending", "error"), [
    ("", None), ("sys.exit(3)", "handler_failed"), ("time.sleep(30)", "handler_timeout"),
    ("sys.stdout.close(); sys.stderr.close(); os.close(1); os.close(2); time.sleep(30)", "handler_timeout"),
    ("print('x' * 2000000)", "invalid_proposal"),
    ("import signal; os.killpg(os.getpgrp(), signal.SIGTERM)", "handler_failed"),
])
def test_the_operation_reaps_descendants_that_start_a_session(run, tmp_path, ending, error):
    code = """
import os, time, sys
ready, started = os.pipe()
if not os.fork():
    os.setsid()
    if not os.fork():
        os.setsid()
        for fd in (0, 1, 2):
            os.close(fd)
        with open("grandchild", "w") as stream:
            stream.write(str(os.getpid()))
        os.write(started, b"x")
        time.sleep(30)
        os._exit(0)
    for fd in (0, 1, 2):
        os.close(fd)
    with open("child", "w") as stream:
        stream.write(str(os.getpid()))
    os.write(started, b"x")
    time.sleep(30)
    os._exit(0)
os.read(ready, 1)
os.read(ready, 1)
print('{"result": {}}', flush=True)
""" + ending
    if error:
        problem = refused(run, code, {}, 1 if error == "handler_timeout" else 10)
        assert problem.code == error
        if "killpg" in ending:
            assert problem.details["exit_code"] == -signal.SIGTERM
    else:
        assert run(code, {}) == {"result": {}}
    for path in (tmp_path / "child", tmp_path / "grandchild"):
        assert not Path(f"/proc/{int(path.read_text())}").exists()


@pytest.mark.skipif(not handler._SUBREAPER, reason="Linux with a process tree")
def test_a_detached_child_must_release_the_pipe_before_the_deadline(run, tmp_path):
    code = """
import os, time
if not os.fork():
    os.setsid()
    with open("child", "w") as stream:
        stream.write(str(os.getpid()))
    time.sleep(30)
os._exit(0)
"""
    assert refused(run, code, {}, 0.6).code == "handler_timeout"
    assert not _alive(int((tmp_path / "child").read_text()))


@pytest.mark.skipif(not handler._SUBREAPER, reason="Linux with a process tree")
def test_a_failure_survives_ignored_sigchld_and_signal_exit(run):
    before = signal.signal(signal.SIGCHLD, signal.SIG_IGN)
    try:
        assert refused(run, "raise SystemExit(4)", {}).details == {"exit_code": 4}
        assert refused(run, "import os; os.kill(os.getpid(), 9)", {}).details == {"exit_code": -9}
    finally:
        signal.signal(signal.SIGCHLD, before)
