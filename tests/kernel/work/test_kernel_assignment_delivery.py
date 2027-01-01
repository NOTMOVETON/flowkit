"""What the executor of an assignment receives, in a session of its own and in that of the owner."""

import pytest
from kernel_work import CODE, DESIGN, DESIGN_FILES, INPUTS, PROBLEM, PROJECT, ordered, write_method

ENTRIES = ("Working with FlowKit", "Keep the example reproducible", "Discuss before you design",
           "Current design work", "## Skills", "## Instances")


def test_an_executor_in_another_session_gets_a_complete_answer(lab):
    record = lab.create("owner", "r", child_session="worker", address="code.discuss.architecture",
                        instructions="Answer {{literally}} today.")
    text = lab.opened("worker", record)
    ordered(text, "The example project publishes a format.",
            "## The project of the caller", f"- Code: `{lab.root}/src`",
            "# code.discuss.architecture", "question: What changed?", "scope: D7", "Required on this route: `scope`",
            "the later one wins: the instructions of the extension, then those of the calling skill, "
            "then the user rules for the extension, then the rules of the instance and of its repository, "
            "then the instructions of the assignment",
            "### From the extension `design`", "Compare feasible designs.",
            "### From the calling skill", "Hand over a single paragraph on What changed?.",
            "### Rules of the instance `code`", "Record decisions in the lab documentation.", "Keep it local.",
            "### From the assignment", "Answer {{literally}} today.",
            "## Assignment", f"id: {record['id']}", "status: open", "`assignments.complete`")
    for entry in (*ENTRIES, "Compare the options with the user."):
        assert entry not in text
    # What entries hold too is remembered; what was asked for comes again.
    again = lab.opened("worker", record)
    assert "publishes a format" not in again and "Record decisions" not in again
    ordered(again, "# code.discuss.architecture", "Compare feasible designs.", "Keep it local.", "## Assignment")
    assert lab.opened("worker", record, full=True) == text
    lab.ok("worker", "reset")
    assert lab.opened("worker", record) == text
    assert "Working with FlowKit" in lab.ok("worker", "open")["text"]


def test_the_caller_of_a_route_beats_the_named_one(lab):
    record = lab.create("owner", "r", child_session="worker", address="code.discuss.architecture.research")
    assert (record["instance"], record["address"]) == ("research", "code.discuss.architecture.research")
    text = lab.opened("worker", record)
    ordered(text, "## The project of the caller", f"- Code: `{lab.root}/src`", "# code.discuss.architecture.research",
            f"folder: {lab.root}/research", f"code: {lab.root}/src", "mode: agent", "depth: normal",
            "Reconcile conflicting records.", "Quote the exact revision.")
    assert "Record decisions" not in text and "Keep it local." not in text
    named = lab.create("owner", "n", child_session="worker", address="code.discuss.architecture.research",
                       **{"from": "code.tools"})
    assert f"code: {lab.root}/src" in lab.opened("worker", named)


def test_from_names_the_caller_of_a_direct_address(lab):
    named = lab.create("owner", "1", child_session="worker", **{"from": "code"})
    ordered(lab.opened("worker", named), "## The project of the caller", f"code: {lab.root}/src", "mode: agent")
    alone = lab.opened("worker", lab.create("owner", "2", child_session="worker"))
    assert "mode: agent" in alone
    assert "The project of the caller" not in alone and f"{lab.root}/src" not in alone
    lab.fails("owner", "assignments.create", "unknown_instance", address="research.check", inputs=INPUTS,
              request_id="3", **{"from": "none"})


def test_the_owner_as_executor_continues_its_session(lab):
    record = lab.create("owner", "r", address="code.architecture", instructions="Be brief.")
    first = lab.opened("owner", record)
    ordered(first, "Working with FlowKit", "Keep the example reproducible.", "# code\n", "Discuss before you design.",
            "# code.architecture", "Compare feasible designs.",
            "### Rules of the instance `code`", "Record decisions in the lab documentation.", "Keep it local.", "### From the assignment", "Be brief.",
            "## Assignment")
    assert first.count("Record decisions") == 1 and "The project of the caller" not in first
    second = lab.opened("owner", record)
    assert second.startswith("# code.architecture") and "Be brief." in second
    assert "Working with FlowKit" in lab.opened("owner", record, full=True)
    checked = lab.create("owner", "c", address="research.check")
    assert "mode: agent" in lab.opened("owner", checked)


def test_a_single_call_without_an_instance(lab):
    args = {"address": "ext:study.check", "child_session": "worker"}
    record = lab.create("owner", "r", **args, **{"from": "code"})
    assert record["instance"] is None and record["extension"] == "study@1.0.0"
    text = lab.opened("worker", record)
    ordered(text, "## The project of the caller", "# ext:study.check", f"code: {lab.root}/src", "mode: agent",
            "Compare the cited wording.")
    assert "Rules of the instance" not in text and "folder: /" not in text
    assert lab.complete("worker", record, "done")["status"] == "completed"
    assert lab.ok("owner", "assignments.create", **args, inputs=INPUTS, request_id="no-caller")["instance"] is None
    lab.fails("owner", "assignments.create", "invalid_request", **args, inputs=INPUTS, request_id="work", work="calc",
              **{"from": "code"})
    lab.fails("owner", "assignments.create", "extension_not_installed", address="ext:none.x", inputs=INPUTS,
              request_id="none", **{"from": "code"})


def test_visibility_is_enforced(lab):
    lab.instance("code", CODE + "extensions: {except: [study]}\n")
    for number, address in enumerate(("ext:study.check", "research.check", "code.architecture.research")):
        lab.fails("owner", "assignments.create", "not_visible", address=address, inputs=INPUTS,
                  request_id=str(number), **{"from": "code"})
    assert lab.ok("owner", "assignments.resume") == {"assignments": []}


def test_the_state_of_the_assignment_is_part_of_the_answer(lab):
    lab.write("scope.md", "Only D7.")
    record = lab.create("owner", "r", child_session="worker", inputs={**INPUTS, "scope": {"file": "scope.md"}})
    ordered(lab.opened("worker", record), "## Assignment", "attachments:", "pointer: /scope",
            "`assignments.attachment`")
    lab.ok("worker", "assignments.problem", id=record["id"], request_id="p", problem=PROBLEM)
    ordered(lab.opened("worker", record), "status: needs_input", "request: Provide D8", "Wait until")
    lab.ok("owner", "assignments.correct", id=record["id"], request_id="c", inputs={**INPUTS, "scope": "D8"})
    text = lab.opened("worker", record)
    assert "scope: D8" in text and "problem:" not in text and "pointer:" not in text
    lab.complete("worker", record, "done")
    assert "Nothing is left to do" in lab.opened("worker", record)
    lab.ok("owner", "assignments.problem", id=record["id"], request_id="again", problem={**PROBLEM, "actual": "vague"})
    ordered(lab.opened("worker", record), "status: needs_output", "actual: vague", "Send it again")


@pytest.mark.parametrize("executor", ["owner", "worker"])
def test_opening_an_assignment_begins_its_work(lab, executor):
    lab.work("calc", "question=Why?")
    record = lab.create("owner", "r", child_session=executor, work="calc")
    assert lab.works()["calc"]["status"] == "open"
    ordered(lab.opened(executor, record), "# research.check", "## Work `calc`", "question: Why?", "## Assignment")
    assert (lab.works()["calc"]["status"], lab.works()["calc"]["skill"]) == ("active", "check")
    seen = lab.ok("another", "state", instance="research", target="works.calc")
    assert seen["open_in_another_session"] == ["works.calc"]
    # The executor was shown the record, so it may replace any field of it.
    lab.ok(executor, "set", instance="research", target="works.calc", changes=["question=How?"])


def test_a_refused_opening_does_not_begin_the_work(lab):
    lab.work("first")
    lab.work("next", "after=[first]")
    record = lab.create("owner", "r", work="first")
    lab.fails("owner", "open", "context_overflow", assignment=record["id"], limit_bytes=100)
    waiting = lab.create("owner", "w", work="next")
    lab.fails("owner", "open", "blocked", assignment=waiting["id"])
    assert {name: item["status"] for name, item in lab.works().items()} == {"first": "open", "next": "open"}


def test_the_work_of_an_assignment_must_be_alive(lab):
    lab.work("gone", "status=cancelled")
    for name, code in {"none": "unknown_work", "gone": "work_closed"}.items():
        lab.fails("owner", "assignments.create", code, address="research.check", inputs=INPUTS, request_id=name,
                  work=name)
    lab.fails("owner", "assignments.create", "unknown_part", address="code.discuss", inputs=INPUTS, request_id="x",
              work="calc")


def test_refusals_of_open(lab):
    record = lab.create("owner", "r")
    for extra in ({"address": "code"}, {"inputs": {}}, {"from": "code"}, {"work": "x"}):
        error = lab.fails("owner", "open", "invalid_request", assignment=record["id"], **extra)
        assert error["details"]["arguments"] == list(extra)
    lab.fails("owner", "open", "assignment_not_found", assignment="none")
    lab.fails("owner", "open", "context_overflow", assignment=record["id"], limit_bytes=100)
    delegated = lab.create("owner", "d", child_session="worker")
    size = len(lab.opened("worker", delegated).encode())
    assert lab.opened("worker", delegated, full=True, limit_bytes=size)
    # The closing part about the assignment counts as well.
    lab.fails("worker", "open", "context_overflow", assignment=delegated["id"], full=True,
              limit_bytes=size - 1)


@pytest.mark.parametrize("session", ["owner", "worker"])
def test_the_executor_folder_decides_about_repository_rules(lab, session):
    lab.write("src/AGENTS.md", "Treat this checkout as read-only.\n")
    lab.instance("code", CODE.replace("{code: ../src}", "{code: ../src, rules: ../src/AGENTS.md}"))
    record = lab.create("owner", "r", address="code.discuss.architecture", child_session=session)
    assert "Treat this checkout" in lab.opened(session, record)
    lab.ok(session, "reset")
    assert "Treat this checkout" not in lab.opened(session, record, cwd=str(lab.root / "src"))


@pytest.fixture
def told(lab):
    """A skill whose executors get the entry texts of Core and of the extension."""
    method = {**DESIGN, "version": "1.1.0", "skills": {**DESIGN["skills"], "architecture": {
        **DESIGN["skills"]["architecture"],
        "delegation": {"context": ["core.flowkit", "core.behaviour", "project.instructions", "order"]}}}}
    lab.ok("person", "install", source=str(write_method(lab.root.parent / "told", method, DESIGN_FILES)))
    lab.write("flowkit.yaml", PROJECT.replace("design: {version: 1.0.0}", "design: {version: 1.1.0}"))
    return lab.create("owner", "told", child_session="worker", address="code.architecture")


ONCE = ("# Working with FlowKit", "## What you decide", "Keep the example reproducible", "Discuss before you design",
        "Record decisions in the lab")


def test_entries_do_not_repeat_what_an_assignment_gave(lab, told):
    first = lab.opened("worker", told)
    for text in ONCE:
        assert first.count(text) == 1, text
    shown = lab.ok("worker", "open", address="code.discuss", inputs={"question": "Why?"})
    # The entry of the instance gives only what the assignment did not.
    assert "# code\n" in shown["text"] and not [text for text in ONCE if text in shown["text"]]
    assert "Working with FlowKit" not in lab.ok("worker", "open", address="research")["text"]
    assert "Working with FlowKit" in lab.ok("worker", "open", address="research", full=True)["text"]


def test_an_assignment_does_not_repeat_what_entries_gave(lab, told):
    entry = lab.ok("worker", "open", address="code")
    lab.ok("worker", "ack", token=entry["token"])
    assert not [text for text in ONCE if text not in entry["text"]]
    text = lab.opened("worker", told)
    assert not [item for item in ONCE if item in text]
    ordered(text, "# code.architecture", "### Rules of the instance `code`", "Keep it local.", "## Assignment")


def test_an_unconfirmed_assignment_is_told_again(lab, told):
    first = lab.ok("worker", "open", assignment=told["id"])
    assert lab.ok("worker", "open", assignment=told["id"])["text"] == first["text"]


def test_a_budget_gives_the_entry_texts_of_an_assignment_first(lab, told):
    whole = lab.ok("worker", "open", assignment=told["id"])["text"]
    fitted = lab.ok("worker", "open", assignment=told["id"], budget=len(whole) - 1)
    assert fitted["omitted"] == ["code.architecture"] and "context:core:0" in fitted["delivered"]
    lab.ok("worker", "ack", token=fitted["token"])
    rest = lab.opened("worker", told)
    assert "Working with FlowKit" not in rest and "Record decisions" in rest
