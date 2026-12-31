"""Parts in general: records, documents, conflicts between sessions, switched off and relocated parts."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from kernel_state import TODAY

from flowkit.kernel.extensions.manifest import STATE_CONTRACTS
from flowkit.kernel.state import memory
from flowkit.kernel.state.kinds import KINDS
from flowkit.kernel.state.parts import part_of
from flowkit.kernel.state.service import State


def test_every_declared_kind_is_registered():
    assert KINDS.keys() == STATE_CONTRACTS.keys()


def test_records_follow_their_contract(lab):
    lab.refuses("schema_validation", "queue.dds", "level=1")
    done = lab.set("queue.dds", "tags+=net", "level=1", "due=2027-01-05")
    assert done["fields"] == {"due": "2027-01-05", "level": 1, "tags": ["net"]}
    assert lab.workspace.read("a/state/queue.yaml") == "dds:\n  due: '2027-01-05'\n  level: 1\n  tags:\n  - net\n"
    lab.refuses("schema_validation", "queue.dds", "level=high")
    lab.refuses("schema_validation", "queue.dds", "mood=good")
    lab.refuses("schema_validation", "queue.dds", "due=")
    lab.refuses("invalid_value", "queue.dds", "level+=2")
    lab.refuses("invalid_name", "queue.a:b", "due=x")
    lab.refuses("unknown_record", "queue.none", "level=")
    lab.refuses("invalid_request", "queue", "level=1")
    lab.set("queue.other", "due=x")
    assert lab.set("queue.dds", "due=", "level=", "tags=")["status"] == "removed"
    assert lab.ok("state", instance="a", target="queue")["state"] == {"queue": {"other": {"due": "x"}}}
    lab.fails("state", "unknown_record", instance="a", target="queue.dds")


def test_a_document_is_changed_by_paths(lab):
    lab.set("plan", "goal=Ship", "limits.hours=8", "steps=[one]")
    lab.set("plan", "steps+=two", "limits.hours=9")
    assert lab.workspace.yaml("a/state/plan.yaml") == {"goal": "Ship", "limits": {"hours": 9}, "steps": ["one", "two"]}
    lab.refuses("schema_validation", "plan", "limits.hours=many")
    lab.refuses("schema_validation", "plan", "mood=good")
    lab.refuses("invalid_value", "plan", "goal.inner=x")
    lab.refuses("invalid_request", "plan", "limits..hours=1")
    lab.refuses("invalid_request", "plan.limits", "hours=1")
    lab.set("plan", "limits.hours=", "limits.none=")
    assert lab.ok("state", instance="a", target="plan.limits")["state"] == {"plan.limits": {}}


def test_a_type_change_is_a_change(lab):
    lab.set("plan", "steps=[1]")
    lab.set("plan", "steps+=1.0", "steps+=true", "steps+=1")
    assert lab.workspace.read("a/state/plan.yaml") == "steps:\n- 1\n- 1.0\n- true\n"


def test_sessions_change_different_fields(lab):
    lab.set("works.x", "title=X")
    lab.set("works.x", "now=Reading", session="s2")
    lab.set("works.x", "question=Why?", session="s1")
    assert lab.works()["x"] == {"title": "X", "status": "open", "question": "Why?", "now": "Reading", "updated": TODAY}


def test_parallel_sessions_lose_nothing(lab):
    lab.set("works.x", "title=X")
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda number: lab.set("works.x", f"open+=item {number}", session=f"p{number}"), range(16)))
    assert sorted(lab.works()["x"]["open"]) == sorted(f"item {number}" for number in range(16))


def test_the_same_field_is_never_overwritten_unseen(lab):
    lab.set("works.x", "title=X", "now=One")
    details = lab.refuses("field_changed", "works.x", "now=Two", "question=Why?", session="s2")
    assert (details["field"], details["current"], details["changed"]) == ("now", "One", {"now": "One"})
    assert "question" not in lab.works()["x"]
    lab.set("works.x", "now=Two", session="s2")
    # The first session still remembers its own value.
    assert lab.refuses("field_changed", "works.x", "now=")["current"] == "Two"
    lab.set("works.x", "now=", session="s1")
    # An empty field and an equal value are no loss.
    lab.set("works.x", "now=Three", session="s2")
    lab.set("works.x", "now=Three", session="s3")
    lab.set("works.x", "now=Four", session="s3")


def test_showing_state_counts_as_seeing_it(lab):
    lab.set("works.x", "title=X", "now=One")
    lab.set("plan", "goal=Ship", "limits.hours=8")
    lab.ok("state", instance="a", session="all")
    lab.set("works.x", "now=Two", session="all")
    lab.set("plan", "limits={hours: 9}", session="all")
    lab.ok("state", instance="a", target="works.x", session="one")
    lab.set("works.x", "now=Three", session="one")
    lab.refuses("field_changed", "plan", "goal=Stop", session="one")
    lab.ok("state", instance="a", target="works", session="part")
    lab.set("works.x", "status=active", session="part")
    # A mapping differs as soon as something in it does.
    lab.set("plan", "limits.hours=10", session="all")
    lab.ok("state", instance="a", target="plan", session="part")
    lab.set("plan", "limits.hours=11", session="all")
    lab.refuses("field_changed", "plan", "limits={}", session="part")


def test_list_operations_never_conflict(lab):
    lab.set("works.x", "title=X", "open=[One]")
    lab.set("works.x", "open+=Two", session="s2")
    lab.set("works.x", "open-=One", session="s3")
    assert lab.works()["x"]["open"] == ["Two"]
    lab.refuses("field_changed", "works.x", "open=[Three]", session="s1")


def test_a_session_key_is_needed_to_change_but_not_to_look(lab):
    lab.set("works.x", "title=X")
    lab.refuses("invalid_session", "works.x", "title=Y", session=None)
    assert lab.ok("state", instance="a", session=None)["state"]["works"]["x"]["title"] == "X"


def test_presence_of_other_sessions(lab, monkeypatch):
    lab.set("works.x", "title=X")
    lab.set("works.y", "title=Y", session="s2")
    assert "open_in_another_session" not in lab.ok("state", instance="a", target="works.x")
    assert lab.ok("state", instance="a")["open_in_another_session"] == ["works.y"]
    assert lab.ok("state", instance="a", target="works.x", session="s2")["open_in_another_session"] == ["works.x"]
    assert lab.set("works.x", "now=Mine", session="s3")["open_in_another_session"] == ["works.x"]
    assert "also open in another session" in lab.text("a", session="s2")
    monkeypatch.setattr(memory, "RECENT_SECONDS", -1)
    assert "open_in_another_session" not in lab.ok("state", instance="a")


def test_parts_can_be_switched_off(lab):
    lab.workspace.write("a/instance.yaml", "format: 1\nextension: sample\nstate: {works: false, queue: false}\n")
    lab.refuses("part_disabled", "works.x", "title=X")
    lab.fails("state", "part_disabled", instance="a", target="works")
    assert lab.ok("state", instance="a")["state"] == {"plan": {}}
    lab.fails("open", "part_disabled", address="a.check", inputs={"task": "x"}, work="x")
    assert "queue" not in lab.refuses("unknown_part", "none.x", "title=X")["known"]


def test_places_can_be_relocated(lab):
    lab.workspace.write("a/instance.yaml",
                        "format: 1\nextension: sample\nplaces: {state: ../memory, archive: old/closed}\n")
    lab.note("n.md")
    lab.set("works.x", "title=X", "materials=[n]")
    assert "x" in lab.workspace.yaml("memory/works.yaml")["works"]
    lab.set("works.x", "status=done", "outcome=Yes")
    assert "x" in lab.workspace.yaml("a/old/closed/works.yaml")["works"]
    assert (lab.root / "a/old/closed/editions/n/1.md").exists() and not (lab.root / "a/archive").exists()


def test_an_operation_replaces_a_part_after_validation(lab):
    from flowkit.kernel.api import Kernel, KernelError
    from flowkit.kernel.commands.storage import open_storage
    from flowkit.kernel.io.paths import UserPaths

    storage = open_storage(Kernel(lab.root, UserPaths.from_environment()))
    state, instance = State(storage), storage.project.instance("a")
    works, queue, plan = (part_of(instance, name) for name in ("works", "queue", "plan"))
    state.replace(works, {"x": {"status": "open", "title": "X"}})
    state.replace(queue, {"r": {"level": 1, "due": "x"}})
    state.replace(plan, {"goal": "Ship"})
    assert state.read(works) == {"x": {"title": "X", "status": "open"}} and state.read(plan) == {"goal": "Ship"}
    for part, content in ((works, {"x": {"title": "X", "status": "done"}}), (queue, {"r": {}}), (queue, {"r": 1}),
                          (plan, {"mood": 1}), (plan, [])):
        with pytest.raises(KernelError):
            state.replace(part, content)
    assert state.read(queue) == {"r": {"due": "x", "level": 1}}


@pytest.mark.parametrize("declared", [
    {"include": "core.notes"}, {"include": "core.works", "file": "x.yaml"}, {"include": "core.works", "fields": ["x"]}])
def test_only_the_standard_works_can_be_included(project, make_extension, declared):
    result = project.call("install", source=str(make_extension(state={"works": declared})))
    assert result["error"]["code"] in ("invalid_manifest", "invalid_fields", "invalid_value")


def test_a_record_is_removed_in_one_step(lab):
    lab.set("queue.dds", "due=soon", "level=1")
    lab.set("queue.net", "due=later")
    target = {"instance": "a", "target": "queue.dds"}
    # Another session has not seen it, so it gets to see what it is about to lose.
    assert lab.fails("set", "field_changed", session="s2", remove=True, **target)["current"] == {
        "due": "soon", "level": 1}
    lab.set("queue.dds", "level=2")
    assert lab.fails("set", "field_changed", session="s2", remove=True, **target)["current"]["level"] == 2
    assert lab.ok("set", session="s2", remove=True, **target)["status"] == "removed"
    assert lab.workspace.yaml("a/state/queue.yaml") == {"net": {"due": "later"}}
    lab.fails("set", "unknown_record", remove=True, **target)


def test_what_cannot_be_removed(lab):
    lab.set("works.x", "title=X")
    lab.set("plan", "goal=G")
    for target in ("works.x", "plan"):
        lab.fails("set", "invalid_request", instance="a", target=target, remove=True)
    lab.fails("set", "invalid_request", instance="a", target="queue", remove=True)
    lab.fails("set", "invalid_request", instance="a", target="queue.x", remove=True, changes=["due=1"])
    lab.fails("set", "invalid_request", instance="a", target="queue.x")
