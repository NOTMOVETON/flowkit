from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

from flowkit.engine.api import dispatch
from flowkit.engine.files import read_yaml
from flowkit.engine.model import EngineError
from flowkit.engine.services import assignments as service
from flowkit.engine.validation import validate


INPUT = {
    "type": "object",
    "required": ["question", "scope"],
    "additionalProperties": False,
    "properties": {
        "question": {"type": "string"},
        "scope": {
            "oneOf": [
                {"type": "string"},
                {
                    "type": "object", "required": ["file"], "additionalProperties": False,
                    "properties": {"file": {"type": "string"}},
                },
            ]
        },
    },
}
OUTPUT = {
    "type": "object",
    "required": ["observation"],
    "additionalProperties": False,
    "properties": {"observation": {"type": "string"}},
}
PROBLEM = {"field": "inputs.scope", "expected": "D8", "actual": "D7", "request": "Provide D8"}


@pytest.fixture
def project(tmp_path, monkeypatch):
    package = SimpleNamespace(ref="research@1.0.0", digest="definition-v1")
    instance = SimpleNamespace(address="lab.research", config={}, space={}, package=package)
    project = SimpleNamespace(root=tmp_path, instances={instance.address: instance})

    def resolve(current, address):
        if address not in ("lab.research.investigate", "lab.research.check"):
            raise EngineError("unknown_skill", "Unknown skill.")
        return SimpleNamespace(
            address=address, instance=instance, skill={}, input_schema=INPUT, output_schema=OUTPUT,
            path=address.split(".")[-1], edge={}, required_inputs=["question", "scope"], chain=(instance,),
        )

    monkeypatch.setattr(service.context, "resolve", resolve, raising=False)
    monkeypatch.setattr(service.context, "validate_inputs", lambda resolved, inputs: validate(resolved.input_schema, inputs), raising=False)
    monkeypatch.setattr(service.context, "validate_outputs", lambda resolved, outputs: validate(resolved.output_schema, outputs), raising=False)
    return project


def call(project, session, verb, **args):
    return service.assignment(project, session, "assignments." + verb, args)


def create(project, session, request_id, **kwargs):
    args = {
        "address": "lab.research.investigate", "inputs": {"question": "What changed?", "scope": "D7"},
        "request_id": request_id, **kwargs,
    }
    return call(project, session, "create", **args)


def complete(project, session, record, request_id, observation="Done", **kwargs):
    return call(
        project, session, "complete", id=record["id"], request_id=request_id,
        expected_revision=kwargs.pop("expected_revision", record["revision"]), outputs={"observation": observation}, **kwargs,
    )


def test_exact_parent_assignment_and_session_ownership(project):
    first = create(project, "root", "first", child_session="coordinator")
    second = create(project, "root", "second", child_session="coordinator")
    one = create(project, "coordinator", "one", child_session="worker-1", parent_id=first["id"], address="lab.research.check")
    two = create(project, "coordinator", "two", child_session="worker-2", parent_id=second["id"], address="lab.research.check")
    assert first["id"] != second["id"]
    direct = create(project, "root", "direct")
    assert not direct["delegated"] and direct["parent_id"] is None
    assert first["delegated"]
    assert service.assignment_for_open(project, "coordinator", first["id"])["address"] == first["address"]
    with pytest.raises(EngineError) as err:
        service.assignment_for_open(project, "root", first["id"])
    assert err.value.code == "assignment_forbidden"
    with pytest.raises(EngineError):
        call(project, "worker-1", "get", id=two["id"])
    with pytest.raises(EngineError):
        service.assignment_for_open(project, "worker-1", two["id"])
    with pytest.raises(EngineError):
        create(project, "root", "bad-parent", parent_id=first["id"])
    with pytest.raises(EngineError):
        complete(project, "coordinator", one, "wrong-executor")

    done = complete(project, "worker-2", two, "completed-2", "B")
    assert done["status"] == "completed" and done["revision"] == 2
    resumed_first = call(project, "coordinator", "resume", id=first["id"])
    resumed_second = call(project, "coordinator", "resume", id=second["id"])
    assert [(item["id"], item["status"]) for item in resumed_first["children"]] == [(one["id"], "open")]
    assert [item["outputs"] for item in resumed_second["children"]] == [{"observation": "B"}]
    assert "children" not in call(project, "root", "resume", id=second["id"])
    assert {item["id"] for item in call(project, "worker-2", "resume")["assignments"]} == {two["id"]}


def test_assignment_pin_ignores_changes_outside_its_space_rules(project):
    instance = project.instances["lab.research"]
    instance.space.update(description="Research", instances={"sibling": {"package": "demo@1.0.0"}})
    record = create(project, "owner", "create")
    instance.space["instances"]["sibling"]["package"] = "demo@2.0.0"
    instance.space["spaces"] = {"unrelated": {}}
    assert service.assignment_for_open(project, "owner", record["id"])["revision"] == 1
    instance.space["description"] = "Different rules"
    with pytest.raises(EngineError) as changed:
        service.assignment_for_open(project, "owner", record["id"])
    assert changed.value.code == "assignment_changed"


def test_static_session_tree_recovery_and_corrections_via_dispatch(example_root):
    cases = read_yaml(Path(__file__).resolve().parents[2] / "examples/engine", "sessions-cases.yaml")
    tree = cases["assignments"]
    ids = {}

    def invoke(actor, operation, **arguments):
        response = dispatch(example_root, actor, operation, arguments)
        assert response["ok"], response
        return response

    check = cases["create_check"]
    for key, node in tree.items():
        parent = node.get("parent_id")
        owner = tree[parent]["session"] if parent else node["session"]
        inputs = {"question": "Which option?"}
        if node["address"].startswith("lab.research."):
            inputs = check["arguments"]["inputs"]
        args = {"address": node["address"], "inputs": inputs, "request_id": key}
        if parent:
            args.update(parent_id=ids[parent], child_session=node["session"])
        if key == check["expected"]["id"]:
            assert owner == check["session"]
            args = {**check["arguments"], "parent_id": ids[parent]}
        result = invoke(owner, "assignments.create", **args)
        ids[key] = result["id"]
        assert result["revision"] == 1 and result["status"] == "open"

    resume = cases["resume"]
    for key in resume["completed_in_order"]:
        invoke(tree[key]["session"], "assignments.complete", id=ids[key], expected_revision=1,
               request_id="complete-" + key, outputs={"observation": key})
    for key, expected in resume["expected"].items():
        resumed = invoke(tree[key]["session"], "assignments.resume", id=ids[key])
        for status, keys in expected.items():
            children = [child for child in resumed["children"] if child["status"] == status]
            assert [child["id"] for child in children] == [ids[k] for k in keys]
            if status == "completed":
                assert [child["outputs"]["observation"] for child in children] == keys

    case = cases["correction"]
    assignment_id = ids[case["assignment"]]
    executor = tree[case["assignment"]]["session"]
    denied = dispatch(example_root, check["session"], "open", {"assignment_id": assignment_id})
    assert denied["error"]["code"] == "assignment_forbidden"
    opened = invoke(executor, "open", assignment_id=assignment_id)
    assert check["arguments"]["inputs"]["question"] in opened["text"]
    assert "checkout/AGENTS.md" not in opened["text"]
    invoke(executor, "reset")
    for event in case["events"]:
        arguments = {
            "assignments.complete": {"outputs": {"observation": "Verified."}},
            "assignments.problem": {"problem": PROBLEM},
            "assignments.correct": {"inputs": {"question": "Which fields?", "scope": "D8"}},
        }[event["operation"]]
        result = invoke(event["actor"], event["operation"], id=assignment_id,
                        request_id=f"change-{event['expected_revision']}",
                        expected_revision=event["expected_revision"], **arguments)
        assert result["status"] == event["status"]
        if result["status"] == "needs_output":
            reopened = invoke(executor, "open", assignment_id=assignment_id)
            assert reopened["problem"] == PROBLEM
            assert reopened["status"] == "needs_output"
    assert result["revision"] == case["expected_revision"]


def test_correction_cycle_and_revision_conflict(project):
    record = create(project, "owner", "create", child_session="worker")
    with pytest.raises(EngineError):
        call(project, "owner", "problem", id=record["id"], expected_revision=1, request_id="reject", problem=PROBLEM)
    problem = call(project, "worker", "problem", id=record["id"], expected_revision=1, request_id="missing-input", problem=PROBLEM)
    assert problem["revision"] == 2 and problem["status"] == "needs_input"
    with pytest.raises(EngineError):
        call(project, "owner", "correct", id=record["id"], expected_revision=2, request_id="malformed", inputs={"question": "D8"})
    assert call(project, "worker", "get", id=record["id"])["revision"] == 2
    corrected = call(project, "owner", "correct", id=record["id"], expected_revision=2, request_id="correct", inputs={"question": "D8?", "scope": "D8"})
    assert corrected["id"] == record["id"] and corrected["status"] == "open" and corrected["revision"] == 3
    assert "problem" not in corrected
    with pytest.raises(EngineError):
        call(project, "worker", "complete", id=record["id"], expected_revision=3, request_id="invalid-output", outputs={"finding": "yes"})
    with pytest.raises(EngineError) as stale:
        complete(project, "worker", record, "stale")
    assert stale.value.code == "stale_revision"
    result = complete(project, "worker", corrected, "first-output")
    assert result["revision"] == 4
    second_problem = call(project, "owner", "problem", id=record["id"], expected_revision=4, request_id="output-issue", problem={**PROBLEM, "field": "outputs.observation"})
    assert second_problem["status"] == "needs_output" and "outputs" not in second_problem
    final = complete(project, "worker", second_problem, "final-output", "Corrected evidence")
    assert final["status"] == "completed" and final["revision"] == 6
    assert final["outputs"]["observation"] == "Corrected evidence"


def test_request_replay_and_strict_validation(project):
    initial = create(project, "owner", "request", child_session="worker")
    repeated = create(project, "owner", "request", child_session="worker")
    assert repeated["id"] == initial["id"] and repeated["mutation"]["status"] == "replayed"
    with pytest.raises(EngineError) as conflict:
        create(project, "owner", "request", child_session="another")
    assert conflict.value.code == "request_id_conflict"
    with pytest.raises(EngineError):
        create(project, "owner", "malformed", inputs={"question": "What?", "scope": "D7", "hidden": True})
    with pytest.raises(EngineError):
        create(project, "owner", "extra", extra=True)
    assert len(call(project, "owner", "resume")["assignments"]) == 1
    initial_result = complete(project, "worker", initial, "answer")
    again = complete(project, "worker", initial, "answer")
    assert initial_result["revision"] == again["revision"] == 2
    assert again["mutation"]["status"] == "replayed"
    with pytest.raises(EngineError) as conflict:
        complete(project, "worker", initial, "answer", "Changed")
    assert conflict.value.code == "request_id_conflict"


def test_pinned_definition_changes_leave_saved_assignment_readable(project):
    record = create(project, "owner", "create", child_session="worker")
    original = create(project, "worker", "child", parent_id=record["id"])
    project.instances["lab.research"].package.digest = "definition-v2"
    assert call(project, "owner", "get", id=record["id"])["revision"] == 1
    with pytest.raises(EngineError) as changed:
        service.assignment_for_open(project, "worker", record["id"])
    assert changed.value.code == "assignment_changed"
    with pytest.raises(EngineError) as changed:
        complete(project, "worker", record, "complete")
    assert changed.value.code == "assignment_changed"
    assert create(project, "worker", "child", parent_id=record["id"])["id"] == original["id"]
    with pytest.raises(EngineError) as changed:
        create(project, "worker", "new-child", parent_id=record["id"])
    assert changed.value.code == "assignment_changed"
    assert call(project, "worker", "resume", id=record["id"])["status"] == "open"


def test_file_snapshot_replay_and_access(project):
    source = project.root / "scope.md"
    source.write_text("original", encoding="utf-8")
    inputs = {"question": "What changed?", "scope": {"file": "scope.md"}}
    record = create(project, "owner", "request", child_session="worker", inputs=inputs)
    assert record["attachments"] == [{"pointer": "/scope", "kind": "file", "path": "scope.md"}]
    source.write_text("new content", encoding="utf-8")
    assert create(project, "owner", "request", child_session="worker", inputs=inputs)["id"] == record["id"]
    assert call(project, "worker", "attachment", id=record["id"], pointer="/scope")["text"] == "original"
    with pytest.raises(EngineError):
        call(project, "other", "attachment", id=record["id"], pointer="/scope")
    with pytest.raises(EngineError):
        create(project, "owner", "missing-file", inputs={"question": "What?", "scope": {"file": "missing.md"}})
    assert len(call(project, "owner", "resume")["assignments"]) == 1
    call(project, "worker", "problem", id=record["id"], expected_revision=1, request_id="bad-scope", problem=PROBLEM)
    missing = {"question": "Change?", "scope": {"file": "missing.md"}}
    with pytest.raises(EngineError):
        call(project, "owner", "correct", id=record["id"], expected_revision=2, request_id="fix-file", inputs=missing)
    assert call(project, "worker", "get", id=record["id"])["revision"] == 2
    assert call(project, "worker", "attachment", id=record["id"], pointer="/scope")["text"] == "original"
    corrected = call(project, "owner", "correct", id=record["id"], expected_revision=2, request_id="fix-file", inputs=inputs)
    assert corrected["revision"] == 3
    assert call(project, "worker", "attachment", id=record["id"], pointer="/scope")["text"] == "new content"


def test_simultaneous_results_preserve_both_children_and_cas(project):
    parent = create(project, "root", "parent")
    one = create(project, "root", "one", child_session="worker-1", parent_id=parent["id"])
    two = create(project, "root", "two", child_session="worker-2", parent_id=parent["id"])
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(complete, project, "worker-1", one, "result-1", "one")
        second = pool.submit(complete, project, "worker-2", two, "result-2", "two")
        assert first.result()["status"] == second.result()["status"] == "completed"
    results = call(project, "root", "resume", id=parent["id"])["children"]
    assert {item["outputs"]["observation"] for item in results} == {"one", "two"}

    contested = create(project, "root", "contested", child_session="worker")
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(complete, project, "worker", contested, str(number), str(number)) for number in range(2)]
        outcomes = []
        for future in futures:
            try:
                outcomes.append(future.result()["status"])
            except EngineError as exc:
                outcomes.append(exc.code)
    assert sorted(outcomes) == ["completed", "stale_revision"]


def test_effective_cross_instance_route_in_installed_example(example_project):
    owner = call(
        example_project, "root", "create", address="lab.code.discuss.architecture",
        inputs={"question": "Where should errors be formed?"}, request_id="architecture",
    )
    delegated_address = "lab.code.discuss.architecture.research"
    research = call(
        example_project, "root", "create", address=delegated_address, parent_id=owner["id"],
        child_session="researcher", inputs={"question": "What format is required?", "scope": "contract@3"},
        request_id="research",
    )
    assert research["address"] == delegated_address and research["instance"] == "lab.research"
    opened = service.assignment_for_open(example_project, "researcher", research["id"])
    assert opened["inputs"]["scope"] == "contract@3"
    with pytest.raises(EngineError):
        call(example_project, "researcher", "complete", id=research["id"], expected_revision=1,
             request_id="incomplete", outputs={"finding": "The schema fixes the format", "sources": []})
    result = call(
        example_project, "researcher", "complete", id=research["id"], expected_revision=1,
        request_id="complete", outputs={"finding": "The schema fixes the format", "sources": ["contract@3"]},
    )
    assert result["status"] == "completed"
    assert call(example_project, "root", "resume", id=owner["id"])["children"][0]["outputs"] == result["outputs"]
