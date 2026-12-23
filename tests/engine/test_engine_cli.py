"""Exercise the published terminal workflow, including failures at delivery time."""

import io
import json
from pathlib import Path
import shutil
import sys

import pytest

from flowkit.engine import cli
from flowkit.engine.api import dispatch

EXAMPLES = Path(__file__).resolve().parents[2] / "examples/engine"


@pytest.fixture
def command(capsys, monkeypatch):
    monkeypatch.delenv("FLOWKIT_SESSION", raising=False)

    def invoke(*args, error=None):
        code = cli.main(["--json", *map(str, args)])
        output = capsys.readouterr()
        assert output.err == ""
        assert code == (1 if error else 0), output.out
        body = json.loads(output.out)
        assert body["ok"] is (error is None)
        if error:
            assert body["error"]["code"] == error, body
        return body

    return invoke


def test_new_project_commands_and_implicit_discovery(tmp_path, command, monkeypatch):
    root = tmp_path / "study notes"
    receipt = command("--root", root, "init")
    assert receipt["core"] == "core@1.0.0" and len(receipt["digest"]) == 64
    marker = (root / "flowkit.yaml").read_bytes()
    command("--root", root, "init", error="already_initialized")
    assert (root / "flowkit.yaml").read_bytes() == marker
    child = root / "a" / "b"
    child.mkdir(parents=True)
    monkeypatch.chdir(child)
    assert command("validate")["instances"] == {"core": "core@1.0.0"}
    assert command("list")["packages"] == [{"ref": receipt["core"], "digest": receipt["digest"]}]
    assert command("install", "--bundled", receipt["core"])["status"] == "unchanged"
    assert "call" in command("tools")["tools"]
    command("open", error="missing_session")
    monkeypatch.setenv("FLOWKIT_SESSION", "a")
    entry = command("open")
    assert "Working with FlowKit" in entry["text"] and "delivered" not in entry
    assert "Working with FlowKit" not in command("open", "core.ontology")["text"]
    assert "Working with FlowKit" in command("open", "core.ontology", "--full")["text"]
    command("request", "acknowledge", error="unknown_operation")
    command("request", "reset")
    assert "Working with FlowKit" in command("open", "core.ontology")["text"]
    assert "Working with FlowKit" in command("--session", "worker", "open", "core.ontology")["text"]
    monkeypatch.chdir(tmp_path)
    command("open", error="project_not_found")


def test_input_documents_and_assignment_recovery(example_root, command, tmp_path):
    base = ("--root", example_root, "--session", "parent")
    address = "lab.code.discuss"
    text = "Compare these notes 📚."
    inputs = tmp_path / "input file.json"
    inputs.write_text(json.dumps({"question": text}))
    rendered = command(*base, "open", address, "--inputs-file", inputs)
    assert text in rendered["text"]
    command(*base, "open", address, "--inputs", "question: hello\nquestion: there", error="invalid_yaml")
    command(*base, "open", address, "--inputs", "[]", error="invalid_yaml")
    command(*base, "open", address, "--inputs", "question: .nan", error="invalid_yaml")
    command(*base, "open", address, "--limit-bytes", "1", error="context_overflow")
    request = tmp_path / "request.yaml"
    request.write_text(f"address: {address}\nrequest_id: a\ninputs:\n  question: {text}\nchild_session: child\n")
    task = command(*base, "request", "assignments.create", "--args-file", request)
    assert "Working with FlowKit" not in command(
        "--root", example_root, "--session", "child", "open", "--assignment-id", task["id"],
    )["text"]
    assert command(*base, "request", "assignments.get", "--args", f'id: "{task["id"]}"')["inputs"] == {
        "question": text,
    }


def test_operation_without_skills_owner_approval_and_replay(tmp_path, command):
    root = tmp_path / "demo"
    root.mkdir()
    shutil.copyfile(EXAMPLES / "progress-project.yaml", root / "flowkit.yaml")
    admin = ("--root", root)
    run = (*admin, "--session", "one")
    source = EXAMPLES / "progress"
    reviewed = command("validate", source)
    assert command(*admin, "install", source)["digest"] == reviewed["digest"]
    assert "handler.py" not in command(*run, "brief", "first.progress")["text"]
    args = {"instance": "first", "operation": "progress", "inputs": {"done": "Verified the parser"},
            "expected_revision": 0, "request_id": "parser-1"}
    call = (*run, "request", "call", "--args", json.dumps(args))
    command(*call, error="untrusted_package")
    command(*admin, "trust", reviewed["ref"], "--digest", "0" * 64, error="digest_mismatch")
    assert command(*admin, "trust", reviewed["ref"], "--digest", reviewed["digest"])["trusted"]
    assert command(*call) == {"ok": True, "done": "Verified the parser", "revision": 1,
                              "mutation": {"status": "saved"}}
    assert command(*call)["mutation"]["status"] == "replayed"
    args["request_id"] = "parser-2"
    command(*run, "request", "call", "--args", json.dumps(args), error="stale_revision")
    args["expected_revision"] = 1
    assert command(*run, "request", "call", "--args", json.dumps(args))["mutation"]["status"] == "unchanged"
    assert command(*run, "request", "state", "--args", "instance: second")["state"] == {}
    assert not command(*admin, "revoke", reviewed["ref"])["trusted"]
    command(*call, error="untrusted_package")


@pytest.mark.parametrize("cut", ["flush", "write"])
def test_failed_transport_never_acknowledges_delivery(example_root, monkeypatch, cut):
    class Interrupted(io.StringIO):
        def write(self, text):
            return 1 if cut == "write" else super().write(text)

        def flush(self):
            if cut == "flush":
                raise BrokenPipeError()
            super().flush()

    address = "lab.code.discuss"
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", Interrupted())
        assert cli.main(["--root", str(example_root), "--session", "first", "open", address]) == 1
    retry = dispatch(example_root, "first", "open", {"address": address})
    assert "Working with FlowKit" in retry["text"]


def test_cli_preserves_extension_owned_fields_including_delivered(tmp_path, command, monkeypatch):
    result = {"ok": True, "text": "OK", "revision": 1, "mutation": {"status": "saved"}, "delivered": 12}
    calls = []

    def request(root, session, name, args):
        calls.append(name)
        return dict(result)

    monkeypatch.setattr(cli.api, "dispatch", request)
    assert command("--root", tmp_path, "--session", "s", "request", "call") == result
    assert calls == ["call"]
