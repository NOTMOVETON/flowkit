"""The process of a handler: its environment, the protocol and the limits."""

import os
import signal

import pytest
from kernel_operations import HANDLER

from flowkit.kernel.errors import KernelError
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


def test_the_time_limit_covers_a_child_that_holds_a_pipe(run, monkeypatch):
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


def test_the_process_is_isolated(run, tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    monkeypatch.setenv("SECRET", "x")
    code = """
import json, os, sys
assert sys.flags.isolated and sys.dont_write_bytecode and sys.flags.utf8_mode
print(json.dumps({"result": {"cwd": os.getcwd(), "secret": os.environ.get("SECRET"), "argv": len(sys.argv)}}))
"""
    assert run(code, {})["result"] == {"cwd": str(tmp_path), "secret": None, "argv": 1}
