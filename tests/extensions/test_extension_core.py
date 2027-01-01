"""Core as agents receive it."""

from __future__ import annotations

import pytest

RELATIONS = {"based_on", "part_of", "requires", "refines", "illustrates", "about"}


def test_a_session_starts_with_the_entry_and_what_it_may_decide(place):
    entry = place.text()
    assert entry.startswith("# Working with FlowKit")
    assert entry.index("ext:core.use-flowkit") < entry.index("## What you decide") < entry.index("# Project")
    assert "Only a person can approve a project" in entry
    assert "Only record or fix a remark at the owner’s explicit request" in entry
    assert "flowkit feedback.add" in entry and "flowkit feedback.list" in entry
    # Notes do not limit an answer, and what is not recorded is not invented.
    answer = entry.partition("## What you answer")[2].partition("# Project")[0]
    assert "invent nothing" in answer and "your own view" in answer
    # What a new work needs, which an agent otherwise learns from errors.
    assert 'title="<title>"' in entry and "letters, digits, `_` and `-`" in entry
    # Whether the commands are tools depends on how the agent got here; the wrapper tells that.
    assert "tool" not in entry.partition("# Project")[0]


def test_the_entry_is_given_once(place):
    token = place.ok("open")["token"]
    place.ok("ack", token=token)
    assert "Working with FlowKit" not in place.ok("open", address="notes")["text"]


@pytest.mark.parametrize("skill, inputs, expected", [
    ("use-flowkit", {"task": "Find a note"}, ["# Use FlowKit", "## Find something", "## Works", "## Something is broken"]),
    ("frame", {"task": "Fix the parser"}, ["task: Fix the parser", "criteria:", "## The brief", "# Frame a task"]),
    ("initialize", {}, ["# Get to know an instance", "flowkit ignore <instance> --add", "proposed_rules"]),
])
def test_skills_open_with_and_without_an_instance(place, skill, inputs, expected):
    for address in (f"notes.{skill}", f"ext:core.{skill}"):
        text = place.text(address, inputs=inputs)
        assert [part for part in expected if part not in text] == []


def test_the_first_acquaintance_knows_its_instance(place):
    assert "instance: notes" in place.text("notes.initialize")
    assert "caller: notes" in place.text("ext:core.initialize", **{"from": "notes"})
    assert place.ok("connect", extension="core", folder="more")["initialize"] == "more.initialize"


def test_the_first_acquaintance_can_be_carried_out(place):
    """Follow the steps of the skill on a folder that already has content."""
    place.write("old/README.md", "# Old notes\n\nSee [the choice](decisions/bus.md).\n")
    place.write("old/decisions/bus.md", "# Which bus\n")
    place.write("old/build/out.txt", "x")
    place.ok("connect", extension="core", folder="old")
    place.ok("describe", instance="old", note="decisions", about="Accepted decisions")
    map_file = place.root / "old/map.yaml"
    map_file.write_text('ignore: ["build/**"]\n' + map_file.read_text(encoding="utf-8"), encoding="utf-8")
    checked = place.ok("check", instance="old")["instances"][0]
    assert checked["new"] == ["README.md", "decisions/bus.md"]
    done = place.ok("register", instance="old", paths=["."], type="note")
    assert done["notes"][0]["unlinked_prose"][0]["target"] == "bus"
    place.ok("link", instance="old", note="readme", relation="about", targets=["bus"])
    instance = place.root / "old/instance.yaml"
    instance.write_text(instance.read_text(encoding="utf-8") + "description: Old notes\nproject: {docs: .}\n",
                        encoding="utf-8")
    assert place.ok("status")["broken"] == []
    assert place.ok("problems", instance="old")["instances"] == [{"instance": "old"}]


def test_a_framed_brief_is_a_valid_result(place):
    made = place.ok("assignments.create", address="ext:core.frame", inputs={"task": "Fix it"}, request_id="r",
                    delegate=True)
    given = place.text(session="worker", assignment=made["id"])
    assert "# Working with FlowKit" in given and "mode: agent" in given
    outputs = {"task": "Make the parser accept empty lines", "context": {"seen": "It stops", "expected": "It goes on"},
               "criteria": "The two failing files parse", "open_questions": ["Are tabs allowed?"]}
    assert place.ok("assignments.complete", session="worker", id=made["id"], outputs=outputs,
                    request_id="r")["status"] == "completed"


def test_types_and_relations_explain_themselves(place):
    known = place.ok("types", instance="notes")
    note = known["types"][0]
    assert note["name"] == "note" and note["when"] and note["template"].endswith("templates/note.md")
    assert {item["name"] for item in known["relations"]} == RELATIONS
    assert all("From the" in item["description"] for item in known["relations"])
