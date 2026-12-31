"""Creation, access, transitions, repeated requests and the fixed definition of assignments."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
import yaml
from kernel_work import CODE, INPUTS, PROBLEM, RESEARCH, STUDY, STUDY_FILES, write_method

from flowkit.kernel import api

CASES = yaml.safe_load((Path(__file__).parent / "assignment_cases.yaml").read_text(encoding="utf-8"))


def test_a_created_record(lab):
    lab.work()
    record = lab.create("owner", "r", child_session="worker", work="calc", instructions="Be brief.",
                        **{"from": "code"})
    identifier = record.pop("id")
    assert record == {
        "address": "research.check", "instance": "research", "extension": "study@1.0.0", "from": "code",
        "work": "calc", "instructions": "Be brief.", "owner_session": "owner", "session": "worker", "parent_id": None,
        "delegated": True, "inputs": INPUTS, "status": "open", "revision": 1,
    }
    for session in ("owner", "worker"):
        assert lab.ok(session, "assignments.get", id=identifier) == {"id": identifier, **record}
    own = lab.create("owner", "own", child_session="owner")
    assert own["session"] == "owner" and not own["delegated"]
    assert not {"from", "work", "instructions", "attachments"} & own.keys()


def test_the_published_tree_recovers_and_accepts_corrections(lab):
    tree, ids = CASES["assignments"], {}
    for key, node in tree.items():
        parent = node.get("parent_id")
        options = {"parent_id": ids[parent], "child_session": node["session"]} if parent else {}
        record = lab.create(tree[parent]["session"] if parent else node["session"], key, address=node["address"],
                            **options)
        ids[key] = record["id"]
    for key in CASES["resume"]["completed_in_order"]:
        lab.complete(tree[key]["session"], {"id": ids[key]}, "complete-" + key, key)
    for key, expected in CASES["resume"]["expected"].items():
        children = lab.ok(tree[key]["session"], "assignments.resume", id=ids[key])["children"]
        for status, keys in expected.items():
            found = [child for child in children if child["status"] == status]
            assert [child["id"] for child in found] == [ids[item] for item in keys]
            if status == "completed":
                assert [child["outputs"] for child in found] == [{"observation": item} for item in keys]

    case = CASES["correction"]
    identifier = ids[case["assignment"]]
    values = {"complete": {"outputs": {"observation": "Verified."}}, "problem": {"problem": PROBLEM},
              "correct": {"inputs": {**INPUTS, "scope": "D8"}}}
    for number, event in enumerate(case["events"]):
        result = lab.ok(event["actor"], "assignments." + event["operation"], id=identifier,
                        request_id=f"change-{number}", **values[event["operation"]])
        assert (result["status"], result["revision"]) == (event["status"], number + 2)
        assert ("problem" in result) == result["status"].startswith("needs_")
        assert ("outputs" in result) == (result["status"] == "completed")


def test_only_owner_and_executor_have_access(lab):
    first = lab.create("root", "first", child_session="coordinator")
    second = lab.create("root", "second", child_session="coordinator")
    one = lab.create("coordinator", "one", child_session="worker-1", parent_id=first["id"])
    two = lab.create("coordinator", "two", child_session="worker-2", parent_id=second["id"])
    for command, args in (("get", {}), ("resume", {}), ("attachment", {"pointer": "/scope"}),
                          ("complete", {"outputs": {"observation": "x"}, "request_id": "x"}),
                          ("problem", {"problem": PROBLEM, "request_id": "x"}),
                          ("correct", {"inputs": INPUTS, "request_id": "x"})):
        lab.fails("worker-1", "assignments." + command, "assignment_forbidden", id=two["id"], **args)
        lab.fails("worker-1", "assignments." + command, "assignment_not_found", id="none", **args)
    lab.fails("worker-1", "open", "assignment_forbidden", assignment=two["id"])
    # The owner reads the record but neither executes it nor makes children for it.
    lab.fails("root", "open", "assignment_forbidden", assignment=first["id"])
    lab.fails("root", "assignments.create", "assignment_forbidden", address="research.check", inputs=INPUTS,
              request_id="child", parent_id=first["id"])
    lab.fails("root", "assignments.create", "assignment_not_found", address="research.check", inputs=INPUTS,
              request_id="child", parent_id="none")

    lab.complete("worker-2", two, "done", "B")
    children = lab.ok("coordinator", "assignments.resume", id=first["id"])["children"]
    assert [(item["id"], item["status"]) for item in children] == [(one["id"], "open")]
    children = lab.ok("coordinator", "assignments.resume", id=second["id"])["children"]
    assert [item["outputs"] for item in children] == [{"observation": "B"}]
    assert "inputs" not in children[0]
    assert "children" not in lab.ok("root", "assignments.resume", id=second["id"])
    listed = lab.ok("coordinator", "assignments.resume")["assignments"]
    assert [item["id"] for item in listed] == [first["id"], second["id"], one["id"], two["id"]]
    assert not {"inputs", "outputs"} & listed[-1].keys()
    assert lab.ok("stranger", "assignments.resume") == {"assignments": []}


ACTIONS = {"problem": {"problem": PROBLEM}, "correct": {"inputs": INPUTS},
           "complete": {"outputs": {"observation": "x"}}}
TO_STATUS = {"open": [], "needs_input": [("worker", "problem")], "completed": [("worker", "complete")],
             "needs_output": [("worker", "complete"), ("owner", "problem")]}


@pytest.mark.parametrize(("status", "operation", "actor", "expected"), [
    ("open", "problem", "worker", "needs_input"), ("open", "problem", "owner", "assignment_forbidden"),
    ("open", "complete", "worker", "completed"), ("open", "complete", "owner", "assignment_forbidden"),
    ("open", "correct", "owner", "invalid_transition"), ("open", "correct", "worker", "assignment_forbidden"),
    ("needs_input", "correct", "owner", "open"), ("needs_input", "correct", "worker", "assignment_forbidden"),
    ("needs_input", "problem", "worker", "invalid_transition"),
    ("needs_input", "problem", "owner", "invalid_transition"),
    ("needs_input", "complete", "worker", "invalid_transition"),
    ("completed", "problem", "owner", "needs_output"), ("completed", "problem", "worker", "assignment_forbidden"),
    ("completed", "complete", "worker", "invalid_transition"), ("completed", "correct", "owner", "invalid_transition"),
    ("needs_output", "complete", "worker", "completed"), ("needs_output", "problem", "owner", "invalid_transition"),
    ("needs_output", "problem", "worker", "invalid_transition"),
    ("needs_output", "correct", "owner", "invalid_transition"),
])
def test_transitions(lab, status, operation, actor, expected):
    record = lab.create("owner", "create", child_session="worker")
    for number, (session, step) in enumerate(TO_STATUS[status]):
        lab.ok(session, "assignments." + step, id=record["id"], request_id=f"s{number}", **ACTIONS[step])
    before = lab.ok("owner", "assignments.get", id=record["id"])
    assert before["status"] == status
    result = lab.call(actor, "assignments." + operation, id=record["id"], request_id="act", **ACTIONS[operation])
    if result["ok"]:
        assert (result["status"], result["revision"]) == (expected, before["revision"] + 1)
    else:
        assert result["error"]["code"] == expected
        assert lab.ok("owner", "assignments.get", id=record["id"]) == before


def test_one_session_may_play_both_parts(lab):
    record = lab.create("alone", "create")
    for operation, status in (("problem", "needs_input"), ("correct", "open"), ("complete", "completed"),
                              ("problem", "needs_output"), ("complete", "completed")):
        result = lab.ok("alone", "assignments." + operation, id=record["id"],
                        request_id=f"{operation}-{status}", **ACTIONS[operation])
        assert result["status"] == status


def test_inputs_are_checked_at_creation_and_correction(lab):
    def refused(code, inputs, address="research.check"):
        lab.fails("owner", "assignments.create", code, address=address, inputs=inputs, request_id="bad")

    refused("schema_validation", {"question": "What?"})
    refused("schema_validation", {**INPUTS, "hidden": True})
    refused("system_input", {**INPUTS, "mode": "human"})
    refused("schema_validation", {"question": "What?"}, "code.discuss.architecture")
    refused("unknown_skill", INPUTS, "research.none")
    refused("unknown_skill", INPUTS, "research")
    assert lab.ok("owner", "assignments.resume") == {"assignments": []}
    record = lab.create("owner", "bad", child_session="worker")  # a refused request leaves its id free
    lab.ok("worker", "assignments.problem", id=record["id"], request_id="p", problem=PROBLEM)
    lab.fails("owner", "assignments.correct", "schema_validation", id=record["id"], request_id="c",
              inputs={"question": "D8"})
    assert lab.ok("worker", "assignments.get", id=record["id"])["revision"] == 2


def test_outputs_are_checked_with_the_implicit_fields(lab):
    record = lab.create("owner", "create", address="research.investigate")

    def send(outputs, request_id="out"):
        return lab.call("owner", "assignments.complete", id=record["id"], request_id=request_id, outputs=outputs)

    good = {"finding": "The schema fixes the format", "sources": ["contract@3"]}
    for wrong in ({}, {**good, "sources": []}, {**good, "extra": 1}, {**good, "assumptions": "one"},
                  {**good, "open_questions": [1]}, {**good, "brief": "text"}):
        assert send(wrong)["error"]["code"] == "schema_validation"
    full = {**good, "brief": {"question": "What changed?"}, "assumptions": ["D7 is current"], "open_questions": []}
    assert send(full)["outputs"] == full
    plain = lab.create("owner", "core", address="ext:core.use-flowkit", inputs={"task": "Look"})
    done = lab.ok("owner", "assignments.complete", id=plain["id"], request_id="core-out",
                  outputs={"result": "Seen", "assumptions": []})
    assert done["status"] == "completed"


@pytest.mark.parametrize(("command", "args"), [
    ("create", {"address": "research.check", "inputs": INPUTS, "request_id": "r", "expected_revision": 1}),
    ("create", {"address": "research.check", "inputs": INPUTS}),
    ("create", {"address": "research.check", "inputs": "text", "request_id": "r"}),
    ("create", {"address": "research.check", "inputs": INPUTS, "request_id": "r", "instructions": " "}),
    ("complete", {"id": "x", "outputs": {}, "request_id": "r", "expected_revision": 1}),
    ("problem", {"id": "x", "request_id": "r", "problem": {**PROBLEM, "more": "x"}}),
    ("problem", {"id": "x", "request_id": "r", "problem": {"field": "x"}}),
])
def test_argument_shapes(lab, command, args):
    lab.fails("s", "assignments." + command, "schema_validation", **args)


def test_keys_and_names(lab):
    args = {"address": "research.check", "inputs": INPUTS}
    lab.fails("s", "assignments.create", "invalid_request_id", **args, request_id="x" * 257)
    lab.fails("s", "assignments.create", "invalid_request_id", **args, request_id="a\nb")
    lab.fails("s", "assignments.create", "invalid_session", **args, request_id="r", child_session="two words")
    lab.fails("s", "assignments.create", "invalid_name", **args, request_id="r", work="a.b")
    assert api.dispatch("assignments.resume", {}, root=lab.root)["error"]["code"] == "invalid_session"


def test_an_unapproved_project_hands_out_nothing(lab):
    record = lab.create("owner", "create")
    lab.ok("person", "revoke")
    lab.fails("owner", "assignments.get", "project_not_approved", id=record["id"])
    lab.fails("owner", "assignments.create", "project_not_approved", address="research.check", inputs=INPUTS,
              request_id="new")
    lab.fails("owner", "open", "project_not_approved", assignment=record["id"])


def test_a_repeated_request_returns_the_first_result(lab):
    first = lab.create("owner", "same", child_session="worker")
    assert lab.create("owner", "same", child_session="worker") == {**first, "replayed": True}
    for change in ({"child_session": "another"}, {"child_session": "worker", "instructions": "More."},
                   {"child_session": "worker", "work": "calc"}, {"child_session": "worker", "from": "code"},
                   {"child_session": "worker", "inputs": {**INPUTS, "scope": "D8"}}):
        lab.fails("owner", "assignments.create", "request_id_conflict", request_id="same",
                  **{"address": "research.check", "inputs": INPUTS, **change})
    assert len(lab.ok("owner", "assignments.resume")["assignments"]) == 1

    done = lab.complete("worker", first, "answer")
    lab.ok("owner", "assignments.problem", id=first["id"], request_id="again", problem=PROBLEM)
    # A lost answer is repeated as it was, whatever happened since.
    assert lab.complete("worker", first, "answer") == {**done, "replayed": True}
    assert lab.ok("owner", "assignments.get", id=first["id"])["status"] == "needs_output"
    lab.fails("worker", "assignments.complete", "request_id_conflict", id=first["id"], request_id="answer",
              outputs={"observation": "Changed"})
    lab.fails("worker", "assignments.problem", "request_id_conflict", id=first["id"], request_id="answer",
              problem=PROBLEM)
    # Request ids belong to a session.
    assert "replayed" not in lab.create("worker", "same")


def test_parallel_results(lab):
    parent = lab.create("root", "parent")
    children = [lab.create("root", f"child-{n}", child_session=f"worker-{n}", parent_id=parent["id"])
                for n in (1, 2)]
    contested = lab.create("root", "contested", child_session="worker")
    with ThreadPoolExecutor(max_workers=2) as pool:
        both = [pool.submit(lab.complete, f"worker-{n}", child, "result", str(n))
                for n, child in enumerate(children, 1)]
        assert [item.result()["status"] for item in both] == ["completed", "completed"]
        rivals = [pool.submit(lab.call, "worker", "assignments.complete", id=contested["id"], request_id=str(n),
                              outputs={"observation": str(n)}) for n in range(2)]
        results = [item.result() for item in rivals]
    found = lab.ok("root", "assignments.resume", id=parent["id"])["children"]
    assert {item["outputs"]["observation"] for item in found} == {"1", "2"}
    assert sorted(item["ok"] for item in results) == [False, True]
    assert next(item for item in results if not item["ok"])["error"]["code"] == "invalid_transition"


def _new_version(lab, tmp_path):
    changed = {**STUDY, "version": "1.1.0"}
    lab.ok("person", "install", source=str(write_method(tmp_path / "next", changed, STUDY_FILES)))
    lab.write("flowkit.yaml", lab_file(lab).replace("study: {version: 1.0.0}", "study: {version: 1.1.0}"))


def lab_file(lab):
    return (lab.root / "flowkit.yaml").read_text(encoding="utf-8")


CHANGES = {
    "extension": _new_version,
    "configuration": lambda lab, _: lab.instance("research", RESEARCH + "settings: {depth: deep}\n"),
    "skill switched off": lambda lab, _: lab.instance("research", RESEARCH + "skills: {investigate: false}\n"),
    "instance removed": lambda lab, _: lab.write("flowkit.yaml", lab_file(lab).replace(", research]", "]")),
    "caller": lambda lab, _: lab.instance("code", CODE.replace("Current design work", "Other work")),
    "route": lambda lab, _: lab.instance("code", CODE.replace("research.investigate", "ext:study.investigate")),
    "visibility": lambda lab, _: lab.instance("code", CODE + "extensions: none\n"),
}


@pytest.mark.parametrize("change", CHANGES.values(), ids=CHANGES)
def test_a_changed_definition_keeps_the_record_readable(lab, tmp_path, change):
    address = "code.discuss.architecture.research"
    record = lab.create("owner", "create", child_session="worker", address=address)
    child = lab.create("worker", "child", parent_id=record["id"])
    change(lab, tmp_path)
    assert lab.ok("owner", "assignments.get", id=record["id"]) == record
    error = lab.fails("worker", "open", "assignment_changed", assignment=record["id"])
    assert error["details"]["id"] == record["id"]
    lab.fails("worker", "assignments.complete", "assignment_changed", id=record["id"], request_id="out",
              outputs={"finding": "x", "sources": ["y"]})
    lab.fails("worker", "assignments.problem", "assignment_changed", id=record["id"], request_id="p", problem=PROBLEM)
    assert lab.create("worker", "child", parent_id=record["id"])["id"] == child["id"]
    lab.fails("worker", "assignments.create", "assignment_changed", address="code.discuss", inputs=INPUTS,
              request_id="new", parent_id=record["id"])
    assert lab.ok("worker", "assignments.resume", id=record["id"])["children"][0]["id"] == child["id"]


def test_unrelated_changes_do_not_matter(lab):
    record = lab.create("owner", "create", child_session="worker", address="code.discuss.architecture.research")
    lab.instance("code/tools", "extension: design\ndescription: Something else\n")
    lab.write("flowkit.yaml", lab_file(lab).replace("publishes a format", "publishes two formats"))
    assert lab.opened("worker", record)


def test_a_working_folder_fixes_contracts_but_not_texts(lab):
    draft = {"format": 2, "id": "draft", "version": "0.1.0", "description": "Being written", "skills": {
        "try": {"description": "Try it", "inputs": "in.yaml", "instructions": "try.md"}}}
    files = {"in.yaml": "required: [task]\nproperties: {task: What to do}\n", "try.md": "First text.\n"}
    write_method(lab.root / "draft", draft, files)
    lab.write("flowkit.yaml", lab_file(lab).replace("extensions: {", "extensions: {draft: {path: draft}, "))
    record = lab.create("owner", "create", child_session="worker", address="ext:draft.try", inputs={"task": "x"},
                        **{"from": "code"})
    lab.write("draft/try.md", "Second text.\n")
    assert "Second text." in lab.opened("worker", record)
    lab.write("draft/in.yaml", "required: [task]\nproperties: {task: What to do, more: Something}\n")
    lab.fails("worker", "open", "assignment_changed", assignment=record["id"])
