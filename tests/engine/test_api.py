"""Acceptance checks for a client that uses the engine without a Codex process."""

from pathlib import Path

import pytest

from flowkit.engine import api
from flowkit.engine.files import read_yaml
from flowkit.engine.model import EngineError
from flowkit.engine.validation import check_schema, json_text

EXAMPLES = Path(__file__).resolve().parents[2] / "examples/engine"


def test_api_examples_are_live_requests(example_root):
    spec = read_yaml(EXAMPLES, "api-cases.yaml")
    for case in spec["cases"]:
        session = spec["session"]
        actual = api.dispatch(example_root, session, case["operation"], case["arguments"])
        expected = case["expected"]
        assert actual["ok"] is expected.get("ok", True), (case, actual)
        if not actual["ok"]:
            assert set(actual) == {"ok", "error"}
            assert set(actual["error"]) == {"code", "message", "details"}
            assert "Traceback" not in str(actual)
            continue
        text = actual.get("text", "")
        if expected.get("entry") == "core":
            assert "Working with FlowKit" in text
        for address in expected.get("map_includes", []):
            assert f"`{address}`" in text
        for field in ("input", "output", "linked_skill"):
            if field in expected:
                assert expected[field] in text
        if "method" in expected:
            method = ("Compare feasible designs" if case["arguments"]["address"].endswith("architecture")
                      else "Compare the options with the user")
            assert (method in text) == (expected["method"] == "present")
        if "delivered" in actual:
            assert api.dispatch(example_root, session, "acknowledge",
                                {"delivered": actual["delivered"]}) == {"ok": True}


def test_discovery_stops_at_each_inner_marker(tmp_path):
    outer = tmp_path / "outer"
    inner = outer / "nested"
    directory = inner / "source"
    directory.mkdir(parents=True)
    file = directory / "main.txt"
    file.write_text("test")
    assert api.discover(file) is None
    (outer / "flowkit.yaml").write_text("format: 1\n")
    assert api.discover(directory) == outer
    marker = inner / "flowkit.yaml"
    marker.write_text("bad: {")
    assert api.discover(file) == inner
    assert api.dispatch(inner, "here", "open", {})["error"]["code"] == "invalid_yaml"
    assert api.dispatch(directory, "here", "open", {})["error"]["code"] == "project_not_found"
    marker.unlink()
    marker.symlink_to(outer / "flowkit.yaml")
    with pytest.raises(EngineError, match="regular"):
        api.discover(file)
    loop = tmp_path / "loop"
    loop.symlink_to(loop)
    assert api.dispatch(loop, "here", "open", {})["error"]["code"] == "invalid_path"


def test_an_acknowledgment_belongs_to_one_session_and_one_delivery(example_root):
    args = {"address": "lab.code.discuss"}
    first = api.dispatch(example_root, "parent", "open", args)
    assert first["ok"] and "Working with FlowKit" in first["text"]
    assert "token" not in first["text"]
    token = {"delivered": first["delivered"]}
    assert api.dispatch(example_root, "child", "acknowledge", token)["ok"]
    assert api.dispatch(example_root, "parent", "open", args)["text"] == first["text"]
    assert api.dispatch(example_root, "parent", "acknowledge", token)["ok"]
    again = api.dispatch(example_root, "parent", "open", args)
    assert "Working with FlowKit" not in again["text"]
    assert "Compare the options with the user" in again["text"]
    assert api.dispatch(example_root, "child", "open", args)["text"] == first["text"]
    assert api.dispatch(example_root, "parent", "reset", {}) == {"ok": True}
    assert api.dispatch(example_root, "parent", "open", args)["text"] == first["text"]


def test_catalog_is_complete_closed_and_precedes_project_access(tmp_path):
    assert set(api.TOOLS) == {
        "open", "brief", "state", "call", "reset", "notes.read", "notes.save", "search",
        "assignments.create", "assignments.get", "assignments.resume", "assignments.complete",
        "assignments.correct", "assignments.problem", "assignments.attachment",
    }
    for name, tool in api.TOOLS.items():
        check_schema(tool["inputSchema"])
        assert tool["description"].strip()
        assert tool["inputSchema"]["additionalProperties"] is False
        rejected = api.dispatch(tmp_path, "one", name, {"extra": True})
        assert rejected["error"]["code"] == "schema_validation"
        json_text(rejected)
    assert api.dispatch(tmp_path, "one", "trust", {})["error"]["code"] == "unknown_operation"
    assert api.dispatch(tmp_path, "", "open", {})["error"]["code"] == "invalid_session"
    assert not (tmp_path / ".flowkit").exists()


@pytest.mark.parametrize("arguments", [
    {"inputs": {}}, {"mode": "delegated"}, {"address": "lab", "mode": "delegated"},
    {"address": "lab.code", "inputs": {}}, {"assignment_id": "id", "address": "lab.code"},
    {"assignment_id": "id", "mode": "open"}, {"assignment_id": "id", "inputs": {}},
    {"address": "lab.code.discuss", "inputs": {"unknown": 2}},
    {"address": "lab.code.discuss", "inputs": {"question": float("inf")}},
])
def test_bad_calls_never_return_partial_context(example_root, arguments):
    reply = api.dispatch(example_root, "runner", "open", arguments)
    assert reply["ok"] is False and set(reply) == {"ok", "error"}
    json_text(reply)
    assert "Working with FlowKit" in api.dispatch(example_root, "runner", "open", {})["text"]


def test_assigned_open_includes_receipt_and_fences_feedback(example_root):
    def call(actor, name, **args):
        return api.dispatch(example_root, actor, name, args)

    task = call("owner", "assignments.create", address="lab.code.discuss.architecture",
                inputs={"question": "Choose a boundary."}, child_session="architect", request_id="first")
    assert task["ok"], task
    assert not call("other", "open", assignment_id=task["id"])["ok"]
    initial = call("architect", "open", assignment_id=task["id"])
    assert initial["assignment_id"] == task["id"] and initial["revision"] == task["revision"]
    assert "Choose a boundary." in initial["text"] and "Independent experiments" not in initial["text"]
    assert not call("architect", "open", assignment_id=task["id"],
                    limit_bytes=len(initial["text"].encode()) - 1)["ok"]
    objection = {"field": "question", "expected": "A decision", "actual": "```\nMissing constraints",
                 "request": "Give the accepted constraints."}
    report = call("architect", "assignments.problem", id=task["id"], problem=objection,
                  expected_revision=task["revision"], request_id="objection")
    assert report["ok"], report
    resumed = call("architect", "open", assignment_id=task["id"])
    assert resumed["problem"] == objection and resumed["status"] == report["status"]
    assert "````yaml" in resumed["text"] and "Missing constraints" in resumed["text"]
