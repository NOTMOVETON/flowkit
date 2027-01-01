"""Works: fields, transitions, order, closing and reopening."""

import pytest
from kernel_state import CONTRACTS, STATE, TODAY


def test_create_change_and_canonical_file(lab):
    done = lab.set("works.calc", "status=paused", "question=What budget do we accept?", "title=Latency calculation",
                   "open+=Is the clock monotonic?", "estimate=0", "urgent=true")
    assert done["status"] == "created"
    assert list(done["fields"]) == ["title", "status", "urgent", "question", "open", "updated", "estimate"]
    assert lab.workspace.read("a/state/works.yaml") == f"""\
format: 1
works:
  calc:
    title: Latency calculation
    status: paused
    urgent: true
    question: What budget do we accept?
    open:
    - Is the clock monotonic?
    updated: '{TODAY}'
    estimate: 0
"""
    done = lab.set("works.calc", "open+=Second", "open+=Second", "open-=Is the clock monotonic?", "urgent=false",
                   "question=", "estimate=")
    assert done["status"] == "changed"
    assert done["fields"] == {"open": ["Second"], "urgent": None, "question": None, "estimate": None}
    assert lab.works()["calc"] == {"title": "Latency calculation", "status": "paused", "open": ["Second"],
                                   "updated": TODAY}
    lab.set("works.calc", "open-=Second", "open-=Absent")
    assert "open" not in lab.works()["calc"]


def test_values_are_yaml_but_plain_text_stays_whole(lab):
    lab.set("works.x", "title=Fix #3 # now", 'now="Waiting: review"', "after=[]", "outcome=null")
    assert lab.works()["x"]["title"] == "Fix #3 # now" and lab.works()["x"]["now"] == "Waiting: review"
    for text in ("Comparing: two estimates", "`code` first", "- a dash", "~", "007", "Yes, #3", "'tis so",
                 '"One" and two', "First line\n  second: line\n"):
        lab.set("works.x", f"question={text}")
        assert lab.works()["x"]["question"] == text
    for text in ("42", "-1.5", "true", "[a, b]", "{a: b}"):
        lab.refuses("invalid_value", "works.x", f"question={text}")
    lab.set("works.x", 'question="42"')
    assert lab.works()["x"]["question"] == "42"
    lab.set("works.x", "question= ")
    assert "question" not in lab.works()["x"]
    for text in ("[draft] a text", "{unclosed", '"one" and "two"', '"a": "b"'):
        lab.refuses("invalid_yaml", "works.x", f"question={text}")
    lab.refuses("invalid_request", "works.x", "open+=")
    lab.refuses("schema_validation", "works.x", "no operation")
    lab.refuses("invalid_request", "works.x", "=value")


def test_unchanged_values_write_nothing(lab):
    lab.set("works.x", "title=X")
    text = lab.workspace.read("a/state/works.yaml").replace(TODAY, "2020-01-01")
    lab.workspace.write("a/state/works.yaml", text)
    assert lab.set("works.x", "title=X", "open-=none")["status"] == "unchanged"
    assert lab.workspace.read("a/state/works.yaml") == text
    lab.set("works.x", "now=Something")
    assert lab.works()["x"]["updated"] == TODAY


def test_refused_fields_and_names(lab):
    assert lab.refuses("invalid_fields", "works.x", "now=Y")["missing"] == ["title"]
    for given, valid in (("a b", "a-b"), ("замер, часть 2", "замер-часть-2"), ("v1.2", "v1-2"), ("_x!", "x")):
        error = lab.workspace.fails("set", "invalid_name", instance="a", target=f"works.{given}", changes=["title=X"])
        assert error["details"]["suggestion"] == valid and f"'{valid}' would do" in error["message"]
    assert "suggestion" not in lab.workspace.fails("set", "invalid_name", instance="a", target="works.!",
                                                   changes=["title=X"])["details"]
    lab.refuses("invalid_request", "works", "title=X")
    lab.set("works.x", "title=X")
    assert "estimate" in lab.refuses("invalid_fields", "works.x", "mood=good")["known"]
    for change in ("done={a: b}", "updated=2020-01-01", "closed=2020-01-01"):
        lab.refuses("system_input", "works.x", change)
    for change in ("status=started", "title+=Y", "after=y", "urgent=yes", "title=", "open=[1]", "status={}"):
        assert lab.call("set", instance="a", target="works.x", changes=[change])["error"]["code"] in (
            "invalid_value", "invalid_fields"), change
    lab.refuses("invalid_name", "works.x", "after+=two words")
    assert lab.works() == {"x": {"title": "X", "status": "open", "updated": TODAY}}


def test_parents_and_dependencies_must_make_sense(lab):
    lab.set("works.group", "title=Group")
    lab.set("works.x", "title=X", "parent=group")
    lab.refuses("unknown_work", "works.x", "after+=none")
    lab.refuses("unknown_work", "works.y", "title=Y", "parent=none")
    lab.set("works.y", "title=Y", "after=[x]")
    lab.refuses("work_cycle", "works.x", "after+=y")
    lab.refuses("work_cycle", "works.x", "after+=x")
    # The group closes only after x, so x cannot wait for the group.
    assert lab.refuses("work_cycle", "works.x", "after+=group")["works"] == ["x", "group", "x"]
    lab.refuses("work_cycle", "works.group", "parent=x")
    assert "after" not in lab.works()["x"]


def test_a_work_waits_for_its_dependencies(lab):
    lab.set("works.clock", "title=Clock")
    lab.set("works.calc", "title=Calc", "after=[clock]")
    waiting = [{"work": "clock", "status": "open"}]
    assert lab.refuses("blocked", "works.calc", "status=active")["by"] == waiting
    # Nobody can skip the wait by finishing a work that never began.
    assert lab.refuses("blocked", "works.calc", "status=done", "outcome=Guess")["by"] == waiting
    lab.set("works.clock", "status=cancelled")
    lab.ok("reopen", instance="a", target="works.clock")
    assert lab.refuses("blocked", "works.calc", "status=active")["by"] == waiting
    lab.set("works.clock", "status=done", "outcome=Monotonic")
    started = lab.set("works.calc", "status=active")
    assert started["fields"] == {"status": "active"} and "cancelled_prerequisites" not in started
    # A dependency found later does not stop a work that has begun.
    lab.set("works.late", "title=Late")
    lab.set("works.calc", "after+=late", "now=Counting")
    lab.set("works.calc", "status=paused")
    lab.refuses("blocked", "works.calc", "status=active")


def test_a_cancelled_prerequisite_is_named_and_blocks_nobody(lab):
    lab.set("works.clock", "title=Clock", "status=cancelled", "outcome=No need")
    lab.set("works.spare", "title=Spare", "status=cancelled")
    for name in ("calc", "quick", "opened"):
        lab.set(f"works.{name}", f"title={name}", "after=[clock, spare]")
    dropped = [{"work": "clock", "outcome": "No need"}, {"work": "spare"}]
    assert lab.set("works.calc", "status=active")["cancelled_prerequisites"] == dropped
    assert "cancelled_prerequisites" not in lab.set("works.calc", "now=Counting")
    closed = lab.set("works.quick", "status=done", "outcome=Done")
    assert closed["status"] == "closed" and closed["cancelled_prerequisites"] == dropped
    note = "It came after works that were cancelled: `clock` (No need); `spare`."
    assert note in lab.text("a.investigate", work="opened") and note not in lab.text("a.investigate", work="opened")


def test_closing_moves_the_work_and_pins_its_materials(lab):
    lab.note("latency.md", "One\n")
    lab.note("latency.md", "Two\n")
    lab.note("jitter.md", instance="b")
    lab.set("works.filter", "title=Filter")
    lab.set("works.calc", "title=Calc", "parent=filter", "status=active", "materials=[latency, 'a:latency']",
            "materials+=b:jitter", "now=Comparing")
    assert lab.works()["calc"]["materials"] == ["latency", "b:jitter"]
    lab.set("works.calc", "materials-=a:latency", "materials+=latency")
    lab.refuses("outcome_required", "works.calc", "status=done")
    assert lab.refuses("open_children", "works.filter", "status=cancelled")["children"] == ["calc"]

    done = lab.set("works.calc", "status=done", "outcome=20 ms\nis enough")
    assert done["status"] == "closed" and done["file"].endswith("a/archive/works.yaml")
    assert lab.archive() == {"calc": done["fields"]}
    assert done["fields"] == {
        "title": "Calc", "parent": "filter", "status": "done", "now": "Comparing",
        "materials": ["b:jitter@1", "latency@2"], "outcome": "20 ms\nis enough", "updated": TODAY, "closed": TODAY}
    assert lab.workspace.read("a/archive/editions/latency/2.md") == "Two\n"
    assert (lab.root / "b/archive/editions/jitter/1.md").exists()
    assert lab.works() == {"filter": {"title": "Filter", "status": "open", "done": {"calc": "20 ms is enough"},
                                      "updated": TODAY}}
    closed = lab.refuses("work_closed", "works.calc", "title=New")
    assert closed["status"] == "done"
    assert lab.ok("state", instance="a", target="works.calc")["state"]["works.calc"]["closed"] == TODAY

    # The trace of children leaves the live state together with the parent.
    lab.set("works.filter", "status=done", "outcome=Built")
    assert lab.works() == {} and lab.archive()["filter"]["done"] == {"calc": "20 ms is enough"}


def test_a_cancelled_child_leaves_a_trace(lab):
    lab.set("works.p", "title=P")
    lab.set("works.x", "title=X", "parent=p")
    lab.set("works.y", "title=Y", "parent=p")
    lab.set("works.x", "status=cancelled")
    lab.set("works.y", "status=cancelled", "outcome=Not needed")
    assert lab.works()["p"]["done"] == {"x": "cancelled", "y": "cancelled: Not needed"}


def test_closed_works_hold_editions_and_ids(lab):
    lab.note("x.md", "One\n")
    lab.set("works.w", "title=W", "materials=[x]")
    assert lab.fails("describe", "id_in_use", instance="a", note="x", id="z")["used_by"] == ["work a: w"]
    lab.set("works.w", "status=done", "outcome=Yes")
    kept = lab.root / "a/archive/editions/x/1.md"
    lab.note("y.md")
    lab.ok("link", instance="a", note="y", relation="about", targets=["x@1"])
    lab.ok("unlink", instance="a", note="y", relation="about", targets=["x@1"])
    assert kept.exists()
    lab.note("x.md", "Two\n")
    assert not [item for item in lab.ok("problems", instance="a")["instances"] if "unpinned_editions" in item]
    # A broken instance and a part that is switched off still count.
    lab.workspace.write("a/instance.yaml", "format: 1\nextension: sample\nstate: {works: false}\n")
    assert not [item for item in lab.ok("problems", instance="a")["instances"] if "unpinned_editions" in item]
    lab.workspace.write("a/instance.yaml", "format: 1\nextension: sample\n")

    done = lab.ok("reopen", instance="a", target="works.w")
    assert done["deleted_editions"] == ["x@1"] and not kept.exists()
    assert done["fields"] == {"title": "W", "status": "open", "materials": ["x"], "outcome": "Yes", "updated": TODAY}
    assert lab.archive() == {}


def test_editions_pinned_by_broken_or_unreadable_archives_stay(lab):
    lab.note("x.md", "One\n")
    lab.set("works.w", "title=W", "materials=['a:x']", "status=done", "outcome=Yes", instance="b")
    lab.note("y.md")

    def pin_and_unpin():
        lab.ok("link", instance="a", note="y", relation="about", targets=["x@1"])
        return lab.ok("unlink", instance="a", note="y", relation="about", targets=["x@1"])

    good = lab.workspace.read("b/archive/works.yaml")
    lab.workspace.write("b/instance.yaml", "format: 1\nextension: gone\n")
    assert "deleted_editions" not in pin_and_unpin()
    lab.workspace.write("b/instance.yaml", "nonsense")
    assert "deleted_editions" not in pin_and_unpin()
    lab.workspace.write("b/instance.yaml", "format: 1\nextension: sample\n")
    lab.workspace.write("b/archive/works.yaml", "format: 7\n")
    assert "deleted_editions" not in pin_and_unpin()
    lab.workspace.write("b/archive/works.yaml", good)
    lab.ok("reopen", instance="b", target="works.w")
    assert not (lab.root / "a/archive/editions/x/1.md").exists()


def test_materials_must_be_notes_with_a_kept_text(lab):
    lab.set("works.w", "title=W")
    lab.refuses("unknown_note", "works.w", "materials+=none")
    lab.refuses("invalid_note_reference", "works.w", "materials+=two words")
    lab.note("x.md", "One\n")
    lab.refuses("invalid_value", "works.w", "materials+=x@1")
    lab.set("works.w", "materials+=x")
    assert lab.fails("forget", "note_in_use", instance="a", note="x")["used_by"] == ["work a: w"]
    assert lab.ok("forget", instance="a", note="x", force=True)["still_used_by"] == ["work a: w"]
    lab.set("works.w", "now=The note is gone")
    [found] = lab.ok("problems", instance="a")["instances"]
    assert found["dead_materials"] == [{"work": "work a: w", "material": "x", "reason": "unknown_note"}]
    dead = lab.call("set", instance="a", target="works.w", changes=["status=done", "outcome=Yes"])["error"]
    assert dead["code"] == "unknown_note" and dead["details"]["material"] == "x"
    assert "materials-=x" in dead["message"] and "works.w" in dead["message"]
    assert "w" in lab.works() and not (lab.root / "a/archive/works.yaml").exists()
    lab.set("works.w", "status=done", "outcome=Yes", "materials-=x")


def test_a_closed_work_holds_its_materials(lab):
    lab.note("x.md", "One\n")
    lab.set("works.w", "title=W", "materials+=x", "status=done", "outcome=Yes")
    [user] = lab.fails("forget", "note_in_use", instance="a", note="x")["used_by"]
    assert "w" in user


def test_reopening_restores_the_tree(lab):
    lab.set("works.p", "title=P")
    lab.set("works.x", "title=X", "parent=p", "status=done", "outcome=Yes")
    lab.set("works.y", "title=Y")
    lab.ok("reopen", instance="a", target="works.x")
    assert list(lab.works()) == ["p", "y", "x"] and "done" not in lab.works()["p"]
    lab.fails("reopen", "invalid_request", instance="a", target="works.x")
    lab.fails("reopen", "unknown_work", instance="a", target="works.none")
    lab.fails("reopen", "invalid_request", instance="a", target="queue.x")


def test_moving_changes_the_order_of_siblings(lab):
    for name in ("one", "two", "three"):
        lab.set(f"works.{name}", f"title={name}")
    lab.set("works.child", "title=Child", "parent=one")
    done = lab.ok("move", instance="a", target="works.three", place="before", other="works.one")
    assert done["order"] == ["three", "one", "two"] and list(lab.works()) == ["three", "one", "two", "child"]
    assert lab.ok("move", instance="a", target="works.three", place="after", other="two")["order"] == [
        "one", "two", "three"]
    lab.fails("move", "invalid_request", instance="a", target="works.child", place="after", other="two")
    lab.fails("move", "invalid_request", instance="a", target="works.two", place="after", other="two")
    lab.fails("move", "unknown_work", instance="a", target="works.two", place="after", other="none")
    lab.set("works.two", "status=done", "outcome=Yes")
    lab.fails("move", "work_closed", instance="a", target="works.two", place="after", other="one")


@pytest.mark.parametrize("text", [
    "works: {}", "format: 2\nworks: {}", "format: 1\nworks: {x: {title: X, status: done}}",
    "format: 1\nworks: {x: {title: X, status: open, mood: good}}", "- list", "format: ["])
def test_a_damaged_file_is_named_and_left_alone(lab, text):
    lab.workspace.write("a/state/works.yaml", text)
    assert lab.refuses("invalid_state", "works.x", "title=X")["path"].endswith("a/state/works.yaml")
    assert lab.workspace.read("a/state/works.yaml") == text
    assert "`a` — not available" in lab.text() and "Not available" in lab.text("a")


def test_reopening_makes_no_circle(lab):
    lab.set("works.x", "title=X")
    lab.set("works.y", "title=Y", "after=[x]")
    for name in ("x", "y"):
        lab.set(f"works.{name}", "status=done", "outcome=Yes")
    lab.ok("reopen", instance="a", target="works.x")
    lab.set("works.x", "after=[y]")
    before = (lab.workspace.read("a/state/works.yaml"), lab.workspace.read("a/archive/works.yaml"))
    error = lab.workspace.fails("reopen", "work_cycle", instance="a", target="works.y")
    assert error["details"]["works"] == ["y", "x", "y"]
    assert error["message"].endswith("flowkit set a works.x after-=y")
    assert before == (lab.workspace.read("a/state/works.yaml"), lab.workspace.read("a/archive/works.yaml"))
    lab.set("works.x", "after-=y")
    lab.ok("reopen", instance="a", target="works.y")


def test_reopening_makes_no_circle_through_a_parent(lab):
    lab.set("works.group", "title=Group")
    lab.set("works.x", "title=X", "parent=group")
    lab.set("works.x", "status=done", "outcome=Yes")
    lab.set("works.group", "status=done", "outcome=Yes")
    # Two relations of one work, each harmless as long as the other work is closed.
    lab.ok("reopen", instance="a", target="works.x")
    lab.set("works.x", "after=[group]")
    error = lab.workspace.fails("reopen", "work_cycle", instance="a", target="works.group")
    assert error["message"].endswith("flowkit set a works.x after-=group")
    lab.set("works.x", "status=cancelled")
    lab.ok("reopen", instance="a", target="works.group")
    error = lab.workspace.fails("reopen", "work_cycle", instance="a", target="works.x")
    assert error["message"].endswith("Both relations are in x itself. Close group, reopen x, run flowkit set a works.x "
                                     "after-=group, and then reopen group.")
    lab.set("works.group", "status=done")
    lab.ok("reopen", instance="a", target="works.x")
    lab.set("works.x", "after-=group")
    lab.ok("reopen", instance="a", target="works.group")
    assert lab.works()["x"]["parent"] == "group"


def test_an_empty_file_holds_no_works(lab):
    for folder in ("state", "archive"):
        for text in ("", "# nothing yet\n"):
            lab.workspace.write(f"a/{folder}/works.yaml", text)
            assert lab.ok("state", instance="a", target="works")["state"] == {"works": {}}
            lab.fails("reopen", "unknown_work", instance="a", target="works.x")
    lab.set("works.x", "title=X", "status=done", "outcome=Yes")
    assert list(lab.archive()) == ["x"]


CIRCLE = """\
format: 1
works:
  top: {title: Top, status: open}
  a: {title: A, status: active, parent: b}
  b: {title: B, status: open, parent: a, after: [gone, old]}
  c: {title: C, status: open, parent: b, after: [d]}
  d: {title: D, status: open, parent: lost, after: [c]}
"""


def test_disorder_that_no_command_makes_is_shown(lab):
    lab.set("works.old", "title=Old", "status=done", "outcome=Yes")
    lab.workspace.write("a/state/works.yaml", CIRCLE)
    found = lab.ok("problems", instance="a")["instances"][0]
    assert found == {
        "instance": "a",
        "unknown_works": [{"work": "works.b", "after": "gone"}, {"work": "works.d", "parent": "lost"}],
        "work_circles": [{"part": "works", "works": ["a", "b", "a"]}, {"part": "works", "works": ["c", "d", "c"]}]}
    listed = lab.text("a")
    assert all(f"`{name}`" in listed for name in ("top", "a", "b", "c", "d"))
    assert "  - `b` [open]" in listed and "`a` · `a` — A" in lab.text()


def test_damaged_files_are_named_with_the_reason(lab):
    lab.workspace.write("a/state/plan.yaml", "- list\n")
    lab.workspace.write("a/archive/works.yaml", "format: [")
    (lab.root / "b/state/queue.yaml").write_bytes(b"\xff\xff\xff")
    lab.workspace.write("b/instance.yaml", "format: 1\nextension: sample\nstate: {queue: false}\n")
    found = {item["instance"]: item for item in lab.ok("problems")["instances"]}
    assert {name: [(entry["part"], entry["code"]) for entry in item["damaged_state"]]
            for name, item in found.items()} == {
        "a": [("works", "invalid_yaml"), ("plan", "invalid_value")], "b": [("queue", "invalid_utf8")]}
    assert "a/archive/works.yaml" in found["a"]["damaged_state"][0]["message"]
    assert lab.fails("state", "invalid_state", instance="a", target="plan")["reason"]["code"] == "invalid_value"


def test_reopening_names_the_values_of_fields_that_the_extension_dropped(lab, make_extension):
    lab.set("works.x", "title=X", "estimate=6", "status=done", "outcome=Yes")
    source = make_extension("newer", version="2.0.0", state={**STATE, "works": "core.works"}, files=CONTRACTS)
    lab.ok("install", source=str(source))
    lab.ok("upgrade", extension="sample", to="2.0.0")
    done = lab.ok("reopen", instance="a", target="works.x")
    assert done["dropped_fields"] == {"estimate": 6} and "estimate" not in done["fields"]
    assert lab.works()["x"] == done["fields"]
