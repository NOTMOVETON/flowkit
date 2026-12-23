"""Exercise registered operations through the same transactional service as the facade."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from threading import Barrier

import pytest
import yaml

from flowkit.engine.api import dispatch
from flowkit.engine.files import read_yaml
from flowkit.engine.model import EngineError
from flowkit.engine.packages import install_package, load_project, revoke_package, trust_package
from flowkit.engine.services import handler, operations
from flowkit.engine.services.store import serialize, transaction


OUTPUT_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["ok", "mutation", "revision", "done"],
    "properties": {
        "ok": {"const": True},
        "revision": {"type": "integer", "minimum": 0},
        "done": {"type": "string"},
        "mutation": {
            "type": "object", "additionalProperties": False,
            "required": ["status"],
            "properties": {
                "status": {"enum": ["saved", "unchanged", "replayed"]},
                "original_call": {"type": "string", "minLength": 1},
            },
            "if": {"properties": {"status": {"const": "replayed"}}},
            "then": {"required": ["original_call"]},
            "else": {"not": {"required": ["original_call"]}},
        },
    },
}

HANDLER = '''\
import json
import sys
import time

request = json.load(sys.stdin)
done = request["inputs"]["done"]
if done == "timeout":
    time.sleep(60)
elif done == "exit":
    print("internal diagnostic", file=sys.stderr)
    sys.exit(2)
elif done == "oversized":
    sys.stdout.write("x" * (2 * 1024 * 1024))
    sys.exit(0)
elif done == "duplicate":
    print('{"result":{"done":"a","done":"b"}}')
    sys.exit(0)
elif done == "nonfinite":
    print('{"result":{"done":1e1000}}')
    sys.exit(0)
elif done == "malformed":
    print("log line")
elif done == "reserved":
    print(json.dumps({"result": {"done": done, "ok": True}}))
    sys.exit(0)
elif done == "invalid-state":
    print(json.dumps({"result": {"done": done}, "state": {"unknown": done}}))
    sys.exit(0)
elif done == "invalid-output":
    print(json.dumps({"result": {"done": 7}, "state": {"done": done}}))
    sys.exit(0)
elif done == "extra-protocol":
    print(json.dumps({"result": {"done": done}, "extra": True}))
    sys.exit(0)
elif done == "unchanged-read":
    print(json.dumps({"result": {"done": request["state"].get("done", "")}}))
    sys.exit(0)
print(json.dumps({"result": {"done": done}, "state": {**request["state"], "done": done}}))
'''


def write_yaml(path, value):
    path.write_text(yaml.safe_dump(value, sort_keys=False), encoding="utf-8")


def build_operation_project(tmp_path, monkeypatch, output_schema=OUTPUT_SCHEMA, *, helpers=False, code=HANDLER):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    root = tmp_path / "workspace"
    root.mkdir()
    source = tmp_path / "package"
    source.mkdir()
    handler_file = "progress.py"
    if helpers:
        handler_file = "handlers/progress.py"
        (source / "handlers").mkdir()
        (source / "handlers/fk_sibling.py").write_text("def label(): return 'checked '", encoding="utf-8")
        (source / "fk_shared.py").write_text("def combine(a, b): return a + b", encoding="utf-8")
        (source / "json.py").write_text("raise RuntimeError('shadowed stdlib')", encoding="utf-8")
        (root / "fk_caller_only.py").write_text("x = True", encoding="utf-8")
        monkeypatch.setenv("PYTHONPATH", str(root))
        code = """
import importlib.util
import json
import sys
from fk_shared import combine
from fk_sibling import label

assert sys.flags.isolated and sys.dont_write_bytecode
assert sys.argv == [__file__]
assert importlib.util.find_spec('fk_caller_only') is None
request = json.load(sys.stdin)
result = {'done': combine(label(), request['inputs']['done'])}
print(json.dumps({'result': result, 'state': result}))
"""
    (source / handler_file).write_text(code, encoding="utf-8")
    manifest = {
        "format": 1, "id": "progress", "version": "1.0.0", "process": "develop",
        "state": {"schema": {"type": "object", "additionalProperties": False,
                             "properties": {"done": {"type": "string"}}}},
        "operations": {
            "progress": {
                "description": "Save progress", "handler": handler_file,
                "inputs": {"schema": {"type": "object", "additionalProperties": False,
                                      "required": ["done"], "properties": {"done": {"type": "string", "pattern": "\\S"}}}},
                "outputs": {"schema": output_schema},
            },
        },
    }
    write_yaml(source / "extension.yaml", manifest)
    install_package(root, source)
    write_yaml(root / "flowkit.yaml", {"format": 1, "entry": ["first"], "instances": {
        "first": {"package": "progress@1.0.0"}, "second": {"package": "progress@1.0.0"}}})
    project = load_project(root)
    return project


@pytest.fixture
def operation_project(tmp_path, monkeypatch):
    return build_operation_project(tmp_path, monkeypatch)


def trust(project):
    package = project.instances["first"].package
    trust_package(project.root, package.ref, package.digest)


def call(project, done="Verified the parser", *, instance="first", expected=0, request_id="initial"):
    return operations.operation_call(project, "session", instance, "progress", {"done": done},
                                     request_id=request_id, expected_revision=expected)


def test_save_replay_and_independent_instances(operation_project, monkeypatch):
    project = operation_project
    trust(project)
    assert operations.state_read(project, "first") == {"revision": 0, "state": {}}
    saved = call(project)
    assert saved == {"ok": True, "mutation": {"status": "saved"}, "revision": 1,
                     "done": "Verified the parser"}
    unchanged = call(project, expected=1, request_id="unchanged")
    assert unchanged["mutation"] == {"status": "unchanged"}
    assert unchanged["revision"] == 1
    updated = call(project, "Next stage", expected=1, request_id="later")
    assert updated["revision"] == 2
    second = call(project, "Other instance", instance="second", request_id="other")
    assert second["revision"] == 1
    assert operations.state_read(project, "second")["state"] == {"done": "Other instance"}

    def no_handler(*args, **kwargs):
        pytest.fail("replay must not execute a handler")

    monkeypatch.setattr(operations, "run_handler", no_handler)
    restarted = load_project(project.root)
    replayed = call(restarted)
    assert replayed["mutation"]["status"] == "replayed"
    assert replayed["mutation"]["original_call"]
    assert replayed["done"] == saved["done"]
    assert replayed["revision"] == 1
    assert call(restarted, expected=1, request_id="unchanged")["mutation"]["status"] == "replayed"
    assert operations.state_read(restarted, "first") == {"revision": 2, "state": {"done": "Next stage"}}
    with pytest.raises(EngineError) as conflict:
        call(restarted, "Different request")
    assert conflict.value.code == "request_id_conflict"
    with pytest.raises(EngineError) as stale:
        call(restarted, expected=0, request_id="stale")
    assert stale.value.code == "stale_revision"
    assert stale.value.details["actual_revision"] == 2
    assert stale.value.details["expected_revision"] == 0


def test_helpers_resolve_only_inside_the_installed_payload_after_stdlib(tmp_path, monkeypatch):
    project = build_operation_project(tmp_path, monkeypatch, helpers=True)
    trust(project)
    approved = project.instances["first"].package
    for instance in ("first", "second"):
        result = call(project, instance, instance=instance, request_id=instance)
        assert result["done"] == "checked " + instance
        assert result["revision"] == 1
        assert load_project(project.root).instances[instance].package.digest == approved.digest
    assert not list(approved.root.rglob("__pycache__"))


def test_independent_processes_cannot_commit_against_a_stale_revision(operation_project):
    trust(operation_project)
    worker = """
import json
import sys
from pathlib import Path
from flowkit.engine.api import dispatch

root, request_id = sys.argv[1:]
reply = dispatch(Path(root), request_id, 'call', {
    'instance': 'first', 'operation': 'progress', 'expected_revision': 0,
    'request_id': request_id, 'inputs': {'done': request_id},
})
print(json.dumps(reply))
"""

    def invoke(request_id):
        response = subprocess.run(
            [sys.executable, "-c", worker, str(operation_project.root), request_id],
            check=True, capture_output=True, timeout=20,
        )
        return json.loads(response.stdout)

    with ThreadPoolExecutor(max_workers=4) as pool:
        replies = list(pool.map(invoke, ["first", "first", "second", "second"]))
    accepted = [item for item in replies if item["ok"]]
    assert sorted(item["mutation"]["status"] for item in accepted) == ["replayed", "saved"]
    assert [item["error"]["code"] for item in replies if not item["ok"]] == ["stale_revision"] * 2
    assert accepted[0]["done"] == accepted[1]["done"]
    assert operations.state_read(operation_project, "first") == {
        "revision": 1, "state": {"done": accepted[0]["done"]},
    }


def test_no_trust_no_execution_or_receipt(operation_project, monkeypatch):
    project = operation_project
    original = operations.run_handler
    monkeypatch.setattr(operations, "run_handler", lambda *a, **k: pytest.fail("untrusted handler executed"))
    with pytest.raises(EngineError) as untrusted:
        call(project)
    assert "trust" in untrusted.value.code
    assert operations.state_read(project, "first")["revision"] == 0
    trust(project)
    monkeypatch.setattr(operations, "run_handler", original)
    assert call(project)["revision"] == 1


@pytest.mark.parametrize("done, error", [
    ("timeout", "handler_timeout"), ("exit", "handler_failed"),
    ("oversized", "invalid_proposal"), ("duplicate", "invalid_proposal"),
    ("nonfinite", "invalid_proposal"), ("malformed", "invalid_proposal"),
    ("reserved", "invalid_proposal"), ("extra-protocol", "invalid_proposal"),
    ("invalid-state", "schema_validation"), ("invalid-output", "schema_validation"),
])
def test_handler_failures_are_atomic(operation_project, monkeypatch, done, error):
    project = operation_project
    trust(project)
    if done == "timeout":
        monkeypatch.setattr(handler, "TIMEOUT_SECONDS", 0.1)
    with pytest.raises(EngineError) as failure:
        call(project, done)
    assert failure.value.code == error
    assert operations.state_read(project, "first") == {"revision": 0, "state": {}}
    # The failed request ID has no successful receipt and may be corrected.
    monkeypatch.setattr(handler, "TIMEOUT_SECONDS", 10)
    assert call(project)["revision"] == 1


def test_invalid_inputs_and_unknown_name_are_rejected(operation_project, monkeypatch):
    project = operation_project
    trust(project)
    monkeypatch.setattr(operations, "run_handler", lambda *a, **k: pytest.fail("invalid request executed"))
    with pytest.raises(EngineError):
        call(project, "   ")
    with pytest.raises(EngineError):
        operations.operation_call(project, "session", "first", "progress.py", {"done": "Good"},
                                  request_id="unknown", expected_revision=0)
    with pytest.raises(EngineError):
        operations.operation_call(project, "session", "first", "progress", {"done": "Good", "extra": 1},
                                  request_id="extra", expected_revision=0)
    assert operations.state_read(project, "first")["revision"] == 0


def test_concurrent_deliveries_compare_revision_and_replay(operation_project):
    project = operation_project
    trust(project)
    barrier = Barrier(2)

    def deliver(request_id):
        barrier.wait(timeout=5)
        try:
            return call(project, request_id=request_id)
        except EngineError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(deliver, ["same", "same"]))
    assert {reply["mutation"]["status"] for reply in replies} == {"saved", "replayed"}
    assert operations.state_read(project, "first")["revision"] == 1

    def compete(request_id):
        barrier.wait(timeout=5)
        try:
            return call(project, request_id, expected=1, request_id=request_id)
        except EngineError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(compete, ["one", "two"]))
    assert "stale_revision" in replies
    assert sum(isinstance(reply, dict) and reply["mutation"]["status"] == "saved" for reply in replies) == 1
    assert operations.state_read(project, "first")["revision"] == 2


def test_output_contract_must_allow_replay(tmp_path, monkeypatch):
    schema = deepcopy(OUTPUT_SCHEMA)
    schema["properties"]["mutation"]["properties"]["status"] = {"enum": ["saved", "unchanged"]}
    project = build_operation_project(tmp_path, monkeypatch, schema)
    trust(project)
    with pytest.raises(EngineError) as failure:
        call(project)
    assert failure.value.code == "schema_validation"
    assert operations.state_read(project, "first") == {"revision": 0, "state": {}}
    # The receipt must also have rolled back: a different input under the same ID
    # reaches the schema check, not a request ID conflict.
    with pytest.raises(EngineError) as retry:
        call(project, "Different attempt")
    assert retry.value.code == "schema_validation"


def test_omitting_state_keeps_revision_and_trust_is_required_on_replay(operation_project):
    project = operation_project
    trust(project)
    read = call(project, "unchanged-read")
    assert read == {"ok": True, "mutation": {"status": "unchanged"}, "revision": 0, "done": ""}
    saved = call(project, request_id="write")
    assert saved["revision"] == 1
    package = project.instances["first"].package
    revoke_package(project.root, package.ref)
    with pytest.raises(EngineError) as denied:
        call(project, request_id="write")
    assert denied.value.code == "untrusted_package"
    assert operations.state_read(project, "first")["revision"] == 1


@pytest.mark.parametrize("done, error", [
    ("timeout", "handler_timeout"), ("oversized", "invalid_proposal"),
    ("duplicate", "invalid_proposal"), ("nonfinite", "invalid_proposal"),
    ("exit", "handler_failed"), ("malformed", "invalid_proposal"),
])
def test_subprocess_protocol_rejection(tmp_path, monkeypatch, done, error):
    script = tmp_path / "handler.py"
    script.write_text(HANDLER, encoding="utf-8")
    monkeypatch.setattr(handler, "TIMEOUT_SECONDS", 0.3 if done == "timeout" else 10)
    with pytest.raises(EngineError) as failure:
        handler.run_handler(script, tmp_path, {"inputs": {"done": done}, "state": {}, "revision": 0})
    assert failure.value.code == error


def test_subprocess_protocol_success(tmp_path):
    script = tmp_path / "handler.py"
    script.write_text(HANDLER, encoding="utf-8")
    response = handler.run_handler(script, tmp_path, {
        "inputs": {"done": "Готово"}, "state": {"unrelated": True}, "revision": 7})
    assert response == {"result": {"done": "Готово"}, "state": {"unrelated": True, "done": "Готово"}}


def test_timeout_stops_the_process_group_when_a_descendant_holds_a_pipe(tmp_path, monkeypatch):
    script = tmp_path / "handler.py"
    script.write_text(
        "import os, time\n"
        "if os.fork() == 0:\n"
        "    time.sleep(5)\n"
        "os._exit(0)\n",
        encoding="utf-8",
    )
    groups = []
    killpg = os.killpg

    def stop(group, sig):
        assert group != os.getpgrp()
        groups.append((group, sig))
        killpg(group, sig)

    monkeypatch.setattr(handler, "TIMEOUT_SECONDS", 0.3)
    monkeypatch.setattr(os, "killpg", stop)
    with pytest.raises(EngineError) as failure:
        handler.run_handler(script, tmp_path, {})
    assert failure.value.code == "handler_timeout"
    assert len(groups) == 1 and groups[0][1] == signal.SIGKILL


def test_static_operation_cases_via_dispatch(operation_project, monkeypatch):
    project = operation_project
    trust(project)
    cases = read_yaml(Path(__file__).resolve().parents[2] / "examples/engine", "operations-cases.yaml")
    previous = cases["initial"]["first"]
    for revision in range(previous["revision"]):
        done = previous["state"]["done"] if revision == previous["revision"] - 1 else str(revision)
        call(project, done, expected=revision, request_id=f"prepare-{revision}")
    for instance, snapshot in cases["initial"].items():
        assert dispatch(project.root, "owner", "state", {"instance": instance}) == {"ok": True, **snapshot}

    invocations = []

    def run(path, root, request):
        result = handler.run_handler(path, root, request)
        invocations.append((request, result))
        return result

    monkeypatch.setattr(operations, "run_handler", run)
    assert dispatch(project.root, "owner", "call", cases["request"]) == cases["receipt"]
    assert invocations == [(cases["handler_request"], cases["handler_response"])]
    for scenario in cases["after_first_save"]:
        invocations.clear()
        request = {**cases["request"], **scenario["change"]}
        result = dispatch(project.root, "owner", "call", request)
        expected = scenario["expected"]
        assert len(invocations) == expected.get("handler_runs", 1)
        if "error" in expected:
            assert result["error"]["code"] == expected["error"]
            if "actual_revision" in expected:
                assert result["error"]["details"]["actual_revision"] == expected["actual_revision"]
        else:
            assert result["mutation"]["status"] == expected["status"]
            assert result["revision"] == expected["revision"]


@pytest.mark.parametrize(
    "proposal",
    read_yaml(Path(__file__).resolve().parents[2] / "examples/engine", "operations-cases.yaml")["rejected_proposals"],
)
def test_static_invalid_handler_proposals(tmp_path, monkeypatch, proposal):
    script = f"print({json.dumps(proposal)!r})\n"
    project = build_operation_project(tmp_path, monkeypatch, code=script)
    trust(project)
    with pytest.raises(EngineError) as failure:
        call(project)
    assert failure.value.code == "invalid_proposal"
    assert operations.state_read(project, "first") == {"revision": 0, "state": {}}


@pytest.mark.parametrize("package", ["progress", "other"])
def test_incompatible_stored_snapshot_needs_migration_before_running_code(operation_project, monkeypatch, package):
    project = operation_project
    trust(project)
    with transaction(project.root) as db:
        db.execute("INSERT INTO states VALUES ('first', ?, 1, ?)", (package, serialize({"old": True})))
    monkeypatch.setattr(operations, "run_handler", lambda *a: pytest.fail("incompatible state reached handler"))
    with pytest.raises(EngineError) as state_error:
        operations.state_read(project, "first")
    assert state_error.value.code == "state_migration_required"
    with pytest.raises(EngineError) as operation_error:
        call(project, expected=1)
    assert operation_error.value.code == "state_migration_required"
