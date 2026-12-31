"""The examples do what their texts say."""

from __future__ import annotations

from extension_support import EXAMPLES


def add(place, name: str, **fields: str) -> None:
    changes = [f"{key}={value}" for key, value in {"title": name, "status": "waiting", **fields}.items()]
    place.ok("set", instance="reading", target=f"queue.{name}", changes=changes)


def take(place, key: str) -> dict:
    return place.ok("call", human=False, address="reading", operation="next", request_id=key)


def test_the_minimal_example_opens(place):
    folder = str(EXAMPLES / "minimal")
    assert place.fails("connect", extension=folder, folder="names") == "path_not_approved"
    place.ok("approve", path=folder)
    place.ok("connect", extension=folder, folder="names")
    text = place.text("names.name", inputs={"task": "Name the queue"})
    assert "# Name a thing" in text and "task: Name the queue" in text


def test_the_reading_list_is_connected_complete(reading):
    entry = reading.text("reading")
    for part in ("# Reading list", "`summaries` — ", "`reading.frame` — ", "`reading.read` — "):
        assert part in entry
    assert set(reading.ok("state", instance="reading")["state"]) == {"works", "queue"}
    assert "# The first items" in reading.text("reading.initialize")


def test_framing_fills_the_brief_of_reading(reading):
    framed = reading.ok("brief", address="reading.frame")["text"].partition("## Outputs")[2]
    taken = reading.ok("brief", address="reading.read")["text"].partition("## Inputs")[2].partition("## Outputs")[0]
    contract = (EXAMPLES / "reading-list/contracts/brief.yaml").read_text(encoding="utf-8")
    assert contract in framed and contract in taken


def test_the_setting_and_the_note_inputs_reach_the_instructions(reading):
    assert "length: normal. Quote" in reading.text("reading.read", inputs={"source": "raft"})
    reading.ok("settings", address="reading", name="length", value="short")
    text = reading.text("reading.read", inputs={"source": "raft"})
    assert "length: short. Quote" in text and f"folder: {reading.root / 'reading'}" in text
    inputs = {"source": "raft", "known": ["nothing"]}
    assert reading.fails("open", address="reading.read", inputs=inputs) == "unknown_note"


def test_a_team_can_replace_the_form_of_a_summary(reading):
    file = reading.root / "reading/instance.yaml"
    file.write_text(file.read_text(encoding="utf-8") + "skills: {read: {replace: {summary_form: {text: Three lines.}}}}\n",
                    encoding="utf-8")
    text = reading.text("reading.read", inputs={"source": "raft"})
    assert "Three lines." in text and "Form of a summary" not in text and "## Writing a note" in text


def test_the_operation_works_through_the_queue(reading):
    assert take(reading, "0")["found"] is False
    add(reading, "raft")
    add(reading, "paxos", priority="high")
    first = take(reading, "1")
    assert (first["name"], first["item"]["status"], first["saved"]) == ("paxos", "reading", ["queue"])
    again = take(reading, "2")
    assert again["name"] == "paxos" and "saved" not in again
    # The session has not seen what the operation wrote, so the first attempt shows it.
    done = {"instance": "reading", "target": "queue.paxos", "changes": ["status=read"]}
    assert reading.fails("set", **done) == "field_changed"
    reading.ok("set", **done)
    assert take(reading, "3")["name"] == "raft"


def test_the_operation_needs_the_approval_of_a_person(reading):
    reading.ok("unapprove", path=str(EXAMPLES / "reading-list"))
    reading.ok("allow-path", path=str(EXAMPLES))
    assert reading.fails("call", address="reading", operation="next", request_id="1") == "code_not_approved"


def test_notes_types_relation_and_hint(reading):
    reading.write("reading/sources/raft.md", "# Raft\n")
    reading.write("reading/summaries/raft-lag.md", "# What about lag\n")
    source = reading.ok("register", instance="reading", paths=["sources/raft.md"], type="source")
    assert source["effects"][0]["hint"].startswith("Check that the summaries")
    reading.ok("register", instance="reading", paths=["summaries/raft-lag.md"], type="summary")
    reading.ok("link", instance="reading", note="raft-lag", relation="summarises", targets=["raft@1"])
    assert reading.fails("link", instance="reading", note="raft", relation="summarises",
                         targets=["raft-lag"]) == "relation_mismatch"
