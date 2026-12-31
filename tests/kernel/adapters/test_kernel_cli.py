import io
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from flowkit.adapters.cli import consent, main as run
from flowkit.adapters.cli.main import render
from flowkit.kernel import api


def test_agent_commands(sample, capsys):
    root = ["--root", str(sample.root)]
    assert run([*root, "connect", "sample", "notes", "--name", "n"]) == 0
    assert "address: n\n" in capsys.readouterr().out
    assert run([*root, "--json", "settings", "n", "depth", "deep"]) == 0
    assert json.loads(capsys.readouterr().out)["settings"]["depth"]["value"] == "deep"
    assert run([*root, "settings", "n", "depth", "--unset"]) == 0
    assert run([*root, "disconnect", "n"]) == 0


def test_errors_use_the_exit_code(sample, capsys):
    root = ["--root", str(sample.root)]
    assert run([*root, "disconnect", "none"]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "code: unknown_instance" in captured.err
    assert run([*root, "--json", "disconnect", "none"]) == 1
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "unknown_instance"


def test_only_a_terminal_counts_as_a_person(project, monkeypatch, capsys):
    command = ["--root", str(project.root), "config", "search.external", "true"]
    assert run(command) == 1
    assert "human_required" in capsys.readouterr().err
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(consent, "open_terminal", lambda mode: io.StringIO("yes\n"))
    assert run(command) == 0
    assert "value: true" in capsys.readouterr().out


def test_runs_as_a_module(project):
    source = str(Path(api.__file__).resolve().parents[2])
    done = subprocess.run([sys.executable, "-m", "flowkit.adapters.cli", "--root", str(project.root), "status"],
                          capture_output=True, text=True, env={**os.environ, "PYTHONPATH": source})
    assert done.returncode == 0 and "approved: true" in done.stdout


def test_invalid_yaml_argument(project):
    with pytest.raises(SystemExit):
        run(["--root", str(project.root), "config", "search.external", "[1"])


def test_text_results_are_printed_as_text():
    assert render({"ok": True, "text": "Hello\n"}, machine=False) == "Hello"
    assert json.loads(render({"ok": True, "text": "Hello\n"}, machine=True))["text"] == "Hello\n"
