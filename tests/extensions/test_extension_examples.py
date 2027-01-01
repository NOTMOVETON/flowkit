"""The examples do what their texts say."""

from __future__ import annotations

import hashlib
import hmac
import os
import signal
import subprocess
import sys
from urllib.request import urlopen

import pytest

from extension_support import EXAMPLES, REPOSITORY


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


def test_the_signature_is_made_with_a_secret(place, tmp_path):
    folder, key = str(EXAMPLES / "signature"), "fake-signing-key-1"
    place.ok("approve", path=folder)
    place.ok("connect", extension=folder, folder="signature")
    call = {"address": "signature", "operation": "sign", "request_id": "1", "inputs": {"text": "Paid"}}
    assert place.fails("call", **call) == "secret_missing"
    (tmp_path / "key").write_text(key + "\n")
    place.ok("set-secret", name="service/signing", from_file=str(tmp_path / "key"))
    file = place.root / "signature/instance.yaml"
    file.write_text(file.read_text(encoding="utf-8") + "secrets: {signing-key: service/signing}\n", encoding="utf-8")
    assert place.fails("call", **call) == "secret_not_granted"
    place.ok("allow-secret", instance="signature", need="signing-key")
    signature = place.ok("call", human=False, **call)["signature"]
    assert signature == hmac.new(key.encode(), b"Paid", hashlib.sha256).hexdigest()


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
    reading.ok("set", instance="reading", target="queue.paxos", changes=["status=read"])
    assert take(reading, "3")["name"] == "raft"


def test_a_single_read_skips_the_queue_even_when_called_from_a_reading_list(reading):
    add(reading, "raft")
    caller = {"from": "reading"}
    address = "ext:reading-list.read"
    inputs = {"source": "local-paper.md", "length": "short"}
    text = reading.text(address, inputs=inputs, **caller)
    brief = text.partition("## Brief")[2].partition("## Inputs")[0]
    assert "source: local-paper.md" in brief
    assert "\nfolder:" not in brief
    assert "If `folder` is absent, skip the queue and `next`." in text
    assert "use the caller's instructions for where and how to write it" in text
    assert "length: short. Quote" in text
    assert reading.ok("call", address="ext:reading-list", operation="next", request_id="single",
                      **caller)["found"] is False
    state = reading.ok("state", instance="reading", target="queue.raft")["state"]
    assert state["queue.raft"]["status"] == "waiting"


@pytest.mark.parametrize(("address", "summary"), [
    ("reading.read", {"summary": "raft-lag"}),
    ("ext:reading-list.read", {"summary_text": "The notes give two different delays for Raft."}),
])
def test_a_reading_assignment_accepts_a_note_id_or_the_summary_text(reading, address, summary):
    assignment = reading.ok("assignments.create", address=address, inputs={"source": "local-paper.md"},
                            request_id="read", delegate=True, **{"from": "notes"})
    reading.text(assignment=assignment["id"], session="worker")
    result = {"id": assignment["id"], "request_id": "complete", "session": "worker"}
    answer = {"answer": "There are two different delays."}
    assert reading.fails("assignments.complete", outputs=answer, **result) == "schema_validation"
    assert reading.fails("assignments.complete", outputs=summary, **result) == "schema_validation"
    outputs = {**answer, **summary}
    assert reading.ok("assignments.complete", outputs=outputs, **result)["outputs"] == outputs


def test_the_board_shows_the_works_and_the_queue(reading):
    reading.ok("set", instance="reading", target="queue.raft", changes=["title=Raft & Paxos", "status=waiting"])
    [board] = reading.ok("programs", instance="reading", human=False)["programs"]
    assert board["url"] == "http://127.0.0.1:8321/" and board["start"] == "flowkit run reading board"
    code = ("import sys\nfrom flowkit.kernel import api\ndone = api.dispatch('run', {'instance': 'reading', "
            f"'program': 'board', 'arguments': ['--port', '0']}}, root={str(reading.root)!r})\n"
            "sys.exit(done.get('exit_code', 99))\n")
    with subprocess.Popen([sys.executable, "-c", code], env={**os.environ, "PYTHONPATH": str(REPOSITORY)},
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True) as process:
        try:
            address = process.stdout.readline().strip()
            reading.ok("set", instance="reading", target="works.thesis", changes=["title=Read for the thesis"])
            with urlopen(address, timeout=60) as answer:
                page = answer.read().decode()
        finally:
            process.send_signal(signal.SIGINT)
    assert "<li>Raft &amp; Paxos: waiting" in page and "<li>Read for the thesis: open" in page
    assert process.returncode == 0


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
