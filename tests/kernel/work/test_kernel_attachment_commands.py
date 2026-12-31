"""Files of an assignment through the commands."""

import pytest
from kernel_work import INPUTS, PROBLEM


def with_file(kind="file", name="scope.md"):
    return {**INPUTS, "scope": {kind: name}}


def read(lab, session, record, **args):
    return lab.ok(session, "assignments.attachment", id=record["id"], pointer="/scope", **args)


def test_a_snapshot_survives_changes_and_repeated_requests(lab):
    lab.write("scope.md", "original")
    record = lab.create("owner", "r", child_session="worker", inputs=with_file())
    assert record["attachments"] == [{"pointer": "/scope", "kind": "file", "path": "scope.md"}]
    lab.write("scope.md", "new content")
    assert lab.create("owner", "r", child_session="worker", inputs=with_file())["id"] == record["id"]
    for session in ("owner", "worker"):
        assert read(lab, session, record)["content"] == "original"
    lab.fails("worker", "assignments.attachment", "attachment_not_found", id=record["id"], pointer="/question")

    lab.ok("worker", "assignments.problem", id=record["id"], request_id="p", problem=PROBLEM)
    lab.fails("owner", "assignments.correct", "missing_file", id=record["id"], request_id="c",
              inputs=with_file(name="missing.md"))
    assert lab.ok("worker", "assignments.get", id=record["id"])["revision"] == 2
    assert read(lab, "worker", record)["content"] == "original"
    corrected = lab.ok("owner", "assignments.correct", id=record["id"], request_id="c", inputs=with_file())
    assert corrected["revision"] == 3
    assert read(lab, "worker", record)["content"] == "new content"


def test_a_path_stays_live(lab):
    lab.write("scope.md", "original")
    record = lab.create("owner", "r", child_session="worker", inputs=with_file("path"))
    lab.write("scope.md", "new content")
    assert read(lab, "worker", record)["content"] == "new content"
    (lab.root / "scope.md").unlink()
    lab.fails("worker", "assignments.attachment", "missing_file", id=record["id"], pointer="/scope")


def test_parts_and_limits(lab):
    lab.write("scope.md", "x" * 8192 + "end")
    record = lab.create("owner", "r", inputs=with_file())
    first = read(lab, "owner", record)
    assert (len(first["content"]), first["offset"], first["next_offset"]) == (8192, 0, 8192)
    rest = read(lab, "owner", record, offset=8192, limit=65536)
    assert (rest["content"], rest["next_offset"]) == ("end", None)
    for wrong in ({"offset": -1}, {"limit": 0}, {"limit": 65537}):
        lab.fails("owner", "assignments.attachment", "schema_validation", id=record["id"], pointer="/scope", **wrong)
    lab.fails("owner", "assignments.attachment", "invalid_attachment", id=record["id"], pointer="/scope", offset=1.0)


@pytest.mark.parametrize(("name", "code"), [
    (".flowkit/lock", "invalid_attachment"), (".git/config", "invalid_attachment"), ("../outside", "invalid_path"),
    (".secrets/key", "invalid_attachment"), ("a/.secrets/key", "invalid_attachment"),
    ("link.md", "invalid_path"), ("missing.md", "missing_file"),
])
def test_forbidden_files_leave_no_assignment(lab, name, code):
    lab.write("scope.md", "text")
    (lab.root / "link.md").symlink_to(lab.root / "scope.md")
    lab.fails("owner", "assignments.create", code, address="research.check", inputs=with_file(name=name),
              request_id="r")
    assert lab.ok("owner", "assignments.resume") == {"assignments": []}
