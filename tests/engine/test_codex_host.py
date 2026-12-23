"""Opt-in installation and model-tool smoke tests for the real local Codex CLI.

Run with FLOWKIT_CODEX_E2E=1. The model endpoint is always a loopback fixture;
no credentials, home directory or existing Codex configuration is inherited.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from codex_fixtures.responses import (
    CALL_ID, CHILD_IDENTITY_CALL_ID, CHILD_MESSAGE, FINAL_MESSAGE, GRANDCHILD_MESSAGE, MODEL,
    SPAWN_CALL_ID, WAIT_CALL_ID, call_result, responses_server,
)


ROOT = Path(__file__).resolve().parents[2]
ENTRY_MARKER = "FLOWKIT_HOST_ENTRY_02A19385"
pytestmark = pytest.mark.skipif(
    os.environ.get("FLOWKIT_CODEX_E2E") != "1",
    reason="set FLOWKIT_CODEX_E2E=1 to test against the installed Codex CLI",
)


def _profile(root):
    paths = {
        "HOME": root / "home",
        "CODEX_HOME": root / "codex-home",
        "XDG_CONFIG_HOME": root / "config",
        "XDG_CACHE_HOME": root / "cache",
        "XDG_DATA_HOME": root / "data",
        "XDG_STATE_HOME": root / "state",
        "XDG_RUNTIME_DIR": root / "runtime",
        "TMPDIR": root / "tmp",
    }
    for path in paths.values():
        path.mkdir(mode=0o700, parents=True)
    unreachable_proxy = "http://127.0.0.1:9"
    return {
        **{key: str(path) for key, path in paths.items()},
        "PATH": os.environ["PATH"],
        "PYTHONNOUSERSITE": "1",
        "HTTP_PROXY": unreachable_proxy,
        "HTTPS_PROXY": unreachable_proxy,
        "ALL_PROXY": unreachable_proxy,
        "NO_PROXY": "127.0.0.1",
    }


def _run(command, env, cwd):
    result = subprocess.run(
        [str(arg) for arg in command],
        env=env,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, (
        f"Command {command!r} exited {result.returncode}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    return result.stdout


def _engine(env, project, *args):
    return _run([sys.executable, "-m", "flowkit.engine", "--root", project, *args], env, ROOT)


def _adapter(env, *args):
    return _run([sys.executable, "-m", "flowkit.codex", *args], env, ROOT)


def _project(tmp_path, env):
    project = tmp_path / "project with spaces"
    project.mkdir()
    _engine(env, project, "init")
    source = tmp_path / "host-package"
    source.mkdir()
    empty_contract = {"schema": {"type": "object", "additionalProperties": False, "properties": {}}}
    extension = {
        "format": 1,
        "id": "host-smoke",
        "version": "1.0.0",
        "process": "orientation",
        "entry": "orient",
        "skills": {
            "orient": {
                "description": "Read entry instructions.",
                "instructions": {"text": ENTRY_MARKER},
                "inputs": empty_contract,
                "outputs": {"schema": {"type": "object", "additionalProperties": False, "properties": {}}},
            },
            "work": {
                "description": "Execute a registered test task.",
                "instructions": {"text": "Use the supplied task label."},
                "inputs": {"schema": {
                    "type": "object", "additionalProperties": False, "required": ["label"],
                    "properties": {"label": {"type": "string"}},
                }},
                "outputs": {"schema": {
                    "type": "object", "additionalProperties": False, "required": ["outcome"],
                    "properties": {"outcome": {"type": "string"}},
                }},
            }
        },
    }
    # Use the project installation route rather than writing into its runtime
    # package store. No handler or separate execution approval is needed.
    (source / "extension.yaml").write_text(yaml.safe_dump(extension), encoding="utf-8")
    _engine(env, project, "install", source)
    manifest_path = project / "flowkit.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    manifest["entry"] = ["host"]
    manifest.setdefault("instances", {})["host"] = {"package": "host-smoke@1.0.0"}
    manifest_path.write_text(yaml.safe_dump(manifest), encoding="utf-8")
    _engine(env, project, "validate")
    (project / "nested docs").mkdir()
    return project


def _snapshot(root):
    return {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}


def _developer_text(request):
    return "\n".join(
        part["text"]
        for item in request["input"]
        if item.get("role") == "developer"
        for part in item.get("content", [])
        if part.get("type") == "input_text"
    )


def _turn(codex, env, cwd, tool_name=None, arguments=None, *, hooks=True, worker=False,
          persist=False, resume=None):
    with responses_server(tool_name, arguments, worker=worker) as fixture:
        command = [
            codex, "exec", "--skip-git-repo-check", "--json",
            "-s", "read-only", "-m", MODEL,
            "-c", 'approval_policy="never"',
            "-c", 'model_provider="offline"',
            "-c", 'model_providers.offline.name="offline"',
            "-c", f'model_providers.offline.base_url="{fixture.url}"',
            "-c", 'model_providers.offline.wire_api="responses"',
            "-c", 'model_providers.offline.request_max_retries=0',
            "-c", 'model_providers.offline.stream_max_retries=0',
        ]
        if hooks:
            # This profile contains only the freshly staged, reviewed plugin.
            command.append("--dangerously-bypass-hook-trust")
        else:
            command.extend(["--disable", "hooks"])
        if resume is not None:
            command.extend(["resume", resume])
        else:
            command.append("--subagents" if worker else "--no-subagents")
            if worker:
                command.extend(["-c", "agents.max_depth=2"])
            if not persist:
                command.append("--ephemeral")
        command.append("Complete the local test turn.")
        try:
            output = _run(command, env, cwd)
        except AssertionError as error:
            raise AssertionError(f"{error}\nLoopback fixture errors: {fixture.errors}") from error
        assert not fixture.errors, fixture.errors
        assert len(fixture.requests) == (16 if worker else 2 if tool_name else 1)
    events = [json.loads(line) for line in output.splitlines() if line.strip()]
    assert any(event.get("type") == "turn.completed" for event in events), events
    assert any(event.get("item", {}).get("text") == FINAL_MESSAGE for event in events), events
    return fixture.requests, events


def _tool_result(requests, events, tool_name):
    completed = [
        event["item"] for event in events
        if event.get("type") == "item.completed"
        and event.get("item", {}).get("type") == "mcp_tool_call"
        and event["item"].get("tool") == tool_name
    ]
    assert len(completed) == 1, events
    assert completed[0]["status"] == "completed", completed[0]
    assert completed[0]["error"] is None, completed[0]
    result = completed[0]["result"]["structured_content"]
    assert result["ok"] is True, result
    outputs = [
        item for item in requests[1]["input"]
        if item.get("type") == "function_call_output" and item.get("call_id") == CALL_ID
    ]
    assert len(outputs) == 1, requests[1]["input"]
    return result, json.dumps(outputs[0]["output"])


def test_installed_codex_plugin_enters_only_activated_projects(tmp_path):
    codex = shutil.which("codex")
    assert codex is not None, "FLOWKIT_CODEX_E2E=1 requires Codex CLI on PATH"
    env = _profile(tmp_path / "profile with spaces")
    clean_cwd = tmp_path / "outside"
    clean_cwd.mkdir()
    # Capture version in the test report for host-specific regressions.
    version = _run([codex, "--version"], env, clean_cwd).strip()
    print(f"Offline integration host: {version}")

    marketplace = tmp_path / "marketplace with spaces"
    _adapter(env, "stage", marketplace)
    _run([codex, "plugin", "marketplace", "add", marketplace, "--json"], env, clean_cwd)
    catalogs = json.loads(_run([codex, "plugin", "marketplace", "list", "--json"], env, clean_cwd))
    assert any(row["name"] == "flowkit-local" for row in catalogs["marketplaces"]), catalogs
    receipt = json.loads(_run([codex, "plugin", "add", "flowkit@flowkit-local", "--json"], env, clean_cwd))
    assert receipt["pluginId"] == "flowkit@flowkit-local", receipt
    list_command = [codex, "plugin", "list", "--marketplace", "flowkit-local", "--available", "--json"]
    installed = json.loads(_run(list_command, env, clean_cwd))["installed"]
    assert len(installed) == 1, installed
    assert installed[0]["pluginId"] == receipt["pluginId"]
    assert installed[0]["version"] == receipt["version"]
    assert installed[0]["enabled"] is True
    cache = Path(env["CODEX_HOME"]) / "plugins" / "cache" / "flowkit-local" / "flowkit"
    cached_plugin = Path(receipt["installedPath"])
    assert cached_plugin.parent == cache
    assert (cached_plugin / "plugin.json").is_file()
    assert (cached_plugin / "scripts" / "launch.sh").is_file()

    # Noninteractive Codex cannot prompt for writes. Approve only the three
    # tools used on synthetic records in this disposable profile.
    config = Path(env["CODEX_HOME"]) / "config.toml"
    with config.open("a", encoding="utf-8") as settings:
        for action in ("assignments_create", "assignments_complete", "call"):
            settings.write(
                f'\n[plugins."flowkit@flowkit-local".mcp_servers.flowkit.tools.flowkit_{action}]\n'
                'approval_mode = "approve"\n'
            )

    project = _project(tmp_path, env)
    nested = project / "nested docs"
    child = project / "inactive child"
    child.mkdir()
    _engine(env, child, "init")
    before = _snapshot(project)

    requests, events = _turn(codex, env, nested, "flowkit_identity", persist=True)
    inactive_thread = next(event["thread_id"] for event in events if event["type"] == "thread.started")
    assert ENTRY_MARKER not in _developer_text(requests[0])
    result, _ = _tool_result(requests, events, "flowkit_identity")
    assert result.get("project") is None
    assert _snapshot(project) == before

    _adapter(env, "activate", project)
    # The saved conversation predates activation. Only a fresh resume hook can
    # deliver the entry marker into this same thread.
    resumed, _ = _turn(codex, env, nested, resume=inactive_thread)
    assert resumed[0]["client_metadata"]["thread_id"] == inactive_thread
    assert ENTRY_MARKER in _developer_text(resumed[0])

    requests, events = _turn(codex, env, nested, "flowkit_identity")
    assert ENTRY_MARKER in _developer_text(requests[0]), events
    thread_id = next(event["thread_id"] for event in events if event["type"] == "thread.started")
    result, model_output = _tool_result(requests, events, "flowkit_identity")
    assert result["session"] == thread_id
    assert result["project"] == str(project.resolve())
    assert thread_id in model_output
    assert str(project.resolve()) in model_output

    # Native Codex spawn_agent and wait_agent use only the loopback endpoint.
    # The worker is deliberately created without forking the parent's history.
    requests, events = _turn(codex, env, nested, worker=True)
    parent_thread = next(event["thread_id"] for event in events if event["type"] == "thread.started")
    parent_requests = [request for request in requests if request["client_metadata"]["thread_id"] == parent_thread]
    worker_thread = call_result(parent_requests[1], SPAWN_CALL_ID)["agent_id"]
    worker_requests = [request for request in requests if request["client_metadata"]["thread_id"] == worker_thread]
    nested_thread = call_result(worker_requests[3], SPAWN_CALL_ID)["agent_id"]
    nested_requests = [request for request in requests if request["client_metadata"]["thread_id"] == nested_thread]
    assert (len(parent_requests), len(worker_requests), len(nested_requests)) == (5, 7, 4)
    assert ENTRY_MARKER in _developer_text(parent_requests[0])
    assert len({parent_thread, worker_thread, nested_thread}) == 3
    for level, (selected, turns) in enumerate([(worker_thread, worker_requests), (nested_thread, nested_requests)], 1):
        assert all(request["client_metadata"]["session_id"] == parent_thread for request in turns)
        assert ENTRY_MARKER not in _developer_text(turns[0])
        assert "FlowKit is available in this worker's active project" in _developer_text(turns[0])
        result = call_result(turns[1], CHILD_IDENTITY_CALL_ID)
        assert result["ok"] is True
        assert result["session"] == selected
        assert result["project"] == str(project.resolve())
        received = json.dumps(turns[2]["input"])
        assert f"assigned-to-level-{level}" in received and ENTRY_MARKER not in received
        assert "Use the supplied task label." in received
        assert f"assigned-to-level-{3 - level}" not in received
        completed = call_result(turns[-1], "complete_assigned")
        assert completed["status"] == "completed" and completed["session"] == selected
        assert completed["outputs"] == {"outcome": f"done-by-level-{level}"}
    first = call_result(parent_requests[2], "create_assigned")
    nested_assignment = call_result(worker_requests[4], "create_assigned")
    assert nested_assignment["parent_id"] == first["id"]
    assert nested_assignment["owner_session"] == worker_thread
    assert GRANDCHILD_MESSAGE in json.dumps(call_result(worker_requests[5], WAIT_CALL_ID))
    assert CHILD_MESSAGE in json.dumps(call_result(parent_requests[3], WAIT_CALL_ID))
    returned = call_result(parent_requests[4], "get_assigned")
    assert returned["outputs"] == {"outcome": "done-by-level-1"}

    # Codex's permission to call a tool is independent of permission to
    # execute a particular installed package in this project.
    package = json.loads(_engine(env, project, "--json", "install", ROOT / "examples/engine/progress"))
    marker = project / "flowkit.yaml"
    manifest = yaml.safe_load(marker.read_text())
    manifest["instances"]["progress"] = {"package": package["ref"]}
    marker.write_text(yaml.safe_dump(manifest))
    args = {
        "instance": "progress", "operation": "progress", "inputs": {"done": "Checked the example"},
        "expected_revision": 0, "request_id": "approval-test",
    }
    requests, _ = _turn(codex, env, nested, "flowkit_call", args)
    assert call_result(requests[1], CALL_ID)["error"]["code"] == "untrusted_package"
    _engine(env, project, "trust", package["ref"], "--digest", package["digest"])
    for status in ("saved", "replayed"):
        requests, events = _turn(codex, env, nested, "flowkit_call", args)
        result, model_output = _tool_result(requests, events, "flowkit_call")
        assert result["mutation"]["status"] == status and result["revision"] == 1
        assert result["done"] == "Checked the example" and status in model_output
    _engine(env, project, "revoke", package["ref"])

    # A nested project marker stops discovery even when the ancestor is active.
    before_child = _snapshot(child)
    requests, events = _turn(codex, env, child, "flowkit_identity")
    assert ENTRY_MARKER not in _developer_text(requests[0])
    result, _ = _tool_result(requests, events, "flowkit_identity")
    assert result.get("project") is None
    assert _snapshot(child) == before_child

    # The explicit fallback works when the hook mechanism is disabled.
    requests, events = _turn(codex, env, nested, "flowkit_open", {"project": str(project.resolve()), "full": True}, hooks=False)
    assert ENTRY_MARKER not in _developer_text(requests[0])
    _, model_output = _tool_result(requests, events, "flowkit_open")
    assert ENTRY_MARKER in model_output

    requests, events = _turn(codex, env, clean_cwd, "flowkit_identity")
    assert ENTRY_MARKER not in _developer_text(requests[0])
    result, _ = _tool_result(requests, events, "flowkit_identity")
    assert result.get("project") is None

    _adapter(env, "deactivate", project)
    before = _snapshot(project)
    requests, events = _turn(codex, env, nested, "flowkit_identity")
    assert ENTRY_MARKER not in _developer_text(requests[0])
    result, _ = _tool_result(requests, events, "flowkit_identity")
    assert result.get("project") is None
    assert _snapshot(project) == before

    _run([codex, "plugin", "remove", "flowkit@flowkit-local", "--json"], env, clean_cwd)
    installed = json.loads(_run(list_command, env, clean_cwd))["installed"]
    assert not installed, installed
    assert not cached_plugin.exists()
    assert _snapshot(project) == before
