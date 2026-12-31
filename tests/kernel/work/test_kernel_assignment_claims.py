"""Assignments made before anybody knows the session that will execute them."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from kernel_work import INPUTS, PROBLEM

ACTIONS = {"get": {}, "resume": {}, "attachment": {"pointer": "/scope"},
           "complete": {"outputs": {"observation": "x"}, "request_id": "x"},
           "problem": {"problem": PROBLEM, "request_id": "x"}, "correct": {"inputs": INPUTS, "request_id": "x"}}


@pytest.fixture
def free(lab):
    return lab.create("owner", "r", delegate=True)


def test_the_first_other_session_becomes_the_executor(lab, free):
    assert (free["session"], free["delegated"], free["claimed"], free["status"]) == (None, True, False, "open")
    text = lab.opened("worker", free)
    assert "mode: agent" in text and "## Assignment" in text
    record = lab.ok("owner", "assignments.get", id=free["id"])
    assert record == {**free, "session": "worker", "claimed": True}
    assert lab.opened("worker", free)  # The executor may open it again.
    assert lab.complete("worker", free, "done")["status"] == "completed"
    listed = lab.ok("worker", "assignments.resume")["assignments"]
    assert [(item["id"], item["claimed"]) for item in listed] == [(free["id"], True)]


def test_a_second_session_hears_who_was_first(lab, free):
    lab.opened("worker", free)
    error = lab.fails("late", "open", "assignment_claimed", assignment=free["id"])
    assert error["details"] == {"id": free["id"], "status": "open"} and "status is open" in error["message"]
    lab.complete("worker", free, "done")
    assert "completed" in lab.fails("late", "open", "assignment_claimed", assignment=free["id"])["message"]
    assert lab.ok("owner", "assignments.get", id=free["id"])["session"] == "worker"


def test_the_owner_does_not_claim_it(lab, free):
    assert "session key of its own" in lab.fails("owner", "open", "assignment_unclaimed",
                                                 assignment=free["id"])["message"]
    lab.fails("owner", "assignments.complete", "assignment_unclaimed", id=free["id"], **ACTIONS["complete"])
    lab.fails("owner", "assignments.problem", "assignment_unclaimed", id=free["id"], **ACTIONS["problem"])
    lab.fails("owner", "assignments.correct", "invalid_transition", id=free["id"], **ACTIONS["correct"])
    assert lab.ok("owner", "assignments.get", id=free["id"]) == free
    assert lab.ok("owner", "assignments.resume", id=free["id"]) == free
    assert lab.ok("owner", "assignments.resume")["assignments"][0]["claimed"] is False
    assert lab.opened("worker", free)


@pytest.mark.parametrize("command", ACTIONS)
def test_only_opening_claims(lab, free, command):
    error = lab.fails("worker", "assignments." + command, "assignment_unclaimed", id=free["id"], **ACTIONS[command])
    assert f"open --assignment {free['id']}" in error["message"]
    lab.fails("worker", "assignments.create", "assignment_unclaimed", address="research.check", inputs=INPUTS,
              request_id="child", parent_id=free["id"])
    assert lab.ok("owner", "assignments.get", id=free["id"]) == free


def test_one_of_two_rivals_wins(lab, free):
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda name: lab.call(name, "open", assignment=free["id"]), ("w1", "w2")))
    assert sorted(item["ok"] for item in results) == [False, True]
    assert next(item for item in results if not item["ok"])["error"]["code"] == "assignment_claimed"


def test_an_answer_that_was_not_given_claims_nothing(lab):
    lab.work("first")
    lab.work("next", "after=[first]")
    record = lab.create("owner", "w", delegate=True, work="next")
    lab.fails("one", "open", "context_overflow", assignment=record["id"], limit_bytes=100)
    lab.fails("one", "open", "blocked", assignment=record["id"])
    assert lab.ok("owner", "assignments.get", id=record["id"]) == record
    lab.ok("owner", "set", instance="research", target="works.first", changes=["status=done", "outcome=x"])
    assert "## Work `next`" in lab.opened("another", record)
    assert lab.works()["next"]["status"] == "active"


def test_a_budget_that_leaves_the_assignment_out_claims_nothing(lab):
    record = lab.create("owner", "b", delegate=True, address="ext:core.frame", inputs={"task": "Look"})
    fitted = lab.ok("one", "open", assignment=record["id"], budget=4000)
    assert fitted["omitted"] == ["ext:core.frame"]
    assert lab.ok("owner", "assignments.get", id=record["id"])["session"] is None
    assert lab.opened("another", record)


def test_a_changed_skill_claims_nothing(lab, free):
    lab.instance("research", "extension: study\ndescription: Other evidence\n")
    lab.fails("worker", "open", "assignment_changed", assignment=free["id"])
    assert lab.ok("owner", "assignments.get", id=free["id"]) == free


def test_attachments_and_children_of_an_executor_that_came_later(lab):
    lab.write("scope.md", "Only D7.")
    parent = lab.create("root", "p", delegate=True, inputs={**INPUTS, "scope": {"file": "scope.md"}})
    where = {"id": parent["id"], "pointer": "/scope"}
    assert lab.ok("root", "assignments.attachment", **where)["content"] == "Only D7."
    lab.opened("middle", parent)
    assert lab.ok("middle", "assignments.attachment", **where)["content"] == "Only D7."
    child = lab.create("middle", "c", delegate=True, parent_id=parent["id"])
    lab.opened("leaf", child)
    lab.complete("leaf", child, "done", "Seen")
    children = lab.ok("middle", "assignments.resume", id=parent["id"])["children"]
    assert [(item["session"], item["claimed"], item["outputs"]) for item in children] == [
        ("leaf", True, {"observation": "Seen"})]


def test_a_correction_goes_to_the_executor(lab, free):
    lab.opened("worker", free)
    lab.ok("worker", "assignments.problem", id=free["id"], request_id="p", problem=PROBLEM)
    fixed = lab.ok("owner", "assignments.correct", id=free["id"], request_id="c", inputs={**INPUTS, "scope": "D8"})
    assert (fixed["session"], fixed["status"]) == ("worker", "open")
    assert "scope: D8" in lab.opened("worker", free)


def test_the_request(lab, free):
    assert lab.create("owner", "r", delegate=True) == {**free, "replayed": True}
    args = {"address": "research.check", "inputs": INPUTS}
    lab.fails("owner", "assignments.create", "request_id_conflict", **args, request_id="r")
    lab.fails("owner", "assignments.create", "invalid_request", **args, request_id="x", delegate=True,
              child_session="worker")
    own = lab.create("owner", "own", delegate=False)
    assert own["session"] == "owner" and "claimed" not in own
