"""Agent-facing commands, local traces and branch-safe subprocess limits."""

import shlex
import sys
from pathlib import Path

import pytest

from flowkit import cli
from flowkit.yamlio import load

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture
def invoke(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "local"))
    workspace = tmp_path / "work"

    def run(*arguments, ok=True):
        monkeypatch.setattr(sys, "argv", ["flowkit", "--workspace", str(workspace), *arguments])
        if ok:
            cli.main()
        else:
            with pytest.raises(SystemExit):
                cli.main()
        result = load(capsys.readouterr().out)
        assert result["ok"] is ok, result
        return result

    run("init", str(workspace))
    run("install", str(EXAMPLES / "portal/extension"))
    run("register", str(EXAMPLES / "portal"))
    return run


def test_delegation_and_exact_opt_in_trace(invoke, tmp_path):
    workspace = tmp_path / "work"
    db = tmp_path / "local/flowkit/trace.sqlite3"
    assert not db.exists()
    guide = invoke("guide")["result"]["instructions"]
    assert guide == (workspace / ".agents/skills/flowkit/SKILL.md").read_text()
    start = invoke("--trace", "--actor", "lead", "start", "portal", "flowkit-slate", "--input", "focus")
    root = start["trace_id"]
    parent = start["result"]["id"]
    child = invoke("--trace-parent", root, "--actor", "lead", "delegate", parent, "slate-discuss",
                   "--revision", "1", "--input", "scenario")
    command = shlex.split(child["result"]["worker_command"])
    received = invoke("--actor", "worker", *command[command.index("--trace-parent"):])
    assert received["result"]["skill"] == "slate-discuss"
    with_details = invoke("trace", root, "--details")["result"]["calls"]
    assert [(x["actor"], x["depth"]) for x in with_details] == [("lead", 0), ("lead", 1), ("worker", 2)]
    assert with_details[-1]["response"] == received
    assert not list(workspace.rglob("trace.sqlite3"))
    assert db.stat().st_mode & 0o077 == 0
    summary = invoke("trace", child["trace_id"])["result"]["calls"]
    assert "response" not in summary[0]
    child_id = child["result"]["child"]["id"]
    invoke("finish", child_id, "--revision", "1", "--result", "decision")
    resumed = invoke("resume", parent)["result"]["run"]
    assert resumed["status"] == "active"
    invoke("finish", parent, "--revision", str(resumed["revision"]), "--result", "closed")


def test_limit_blocks_only_new_subprocess(invoke, tmp_path):
    (tmp_path / "work/flowkit.yaml").write_text("max_subprocess_depth: 1\n")
    root = invoke("start", "portal", "flowkit-slate")["result"]["id"]
    child = invoke("delegate", root, "slate-discuss", "--revision", "1")["result"]["child"]
    rejected = invoke("delegate", child["id"], "extract-concepts", "--revision", "1", ok=False)
    assert "max_subprocess_depth" in rejected["error"]
    resumed = invoke("resume", child["id"])["result"]["run"]
    assert resumed["revision"] == 1 and resumed["children"] == []
    assert invoke("call", "skill.context", "--args", f"{{run: {child['id']}, skill: extract-concepts}}")["ok"]


def test_trace_parent_is_validated_before_mutation(invoke):
    rejected = invoke("--trace-parent", "unknown", "start", "portal", "flowkit-slate", ok=False)
    assert "Unknown trace parent" in rejected["error"]
    assert invoke("call", "run.list")["result"]["runs"] == []
