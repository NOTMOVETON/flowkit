"""A remark belongs to its owner across projects, including after the method has gone away."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import stat

import pytest

from flowkit.kernel import api
from flowkit.kernel.feedback import history

CASE = {"words": "Верни заголовок!\nКак в начале.", "expected": "Title kept", "actual": "Title dropped"}


def test_feedback_has_confirmed_context_and_a_private_copy(sample, user, tmp_path):
    sample.ok("connect", extension="sample", folder="draft")
    sample.ok("set", instance="draft", target="works.page", changes=["title=New page", "status=active"])
    token = sample.ok("open", address="draft.check", work="page")["token"]
    sample.fails("feedback.add", "invalid_request", **CASE)
    sample.ok("ack", token=token)
    sample.fails("open", "unknown_skill", address="draft.unavailable")
    example = sample.write("example.md", "Owner's first example\n")
    # A pointer may refer to a session record the host has not finished writing.
    log = tmp_path / "session.jsonl"
    info = {"host": "demo", "id": "session-1", "plugin_version": "3.2.1", "transcript_path": str(log)}
    answer = api.dispatch("feedback.add", {**CASE, "files": ["example.md"], "cause": "Wrong order."},
                          session="s1", root=sample.root, session_info=info)
    assert answer == {"ok": True, "id": "1", "target": "sample", "text": "#1 · sample"}
    saved = user.data / "feedback/sample/1.json"
    assert stat.S_IMODE(saved.stat().st_mode) == 0o600
    assert stat.S_IMODE(saved.parent.stat().st_mode) == 0o700
    assert not log.exists()
    example.unlink()
    item = api.dispatch("feedback.show", {"id": "1"}, session="another")
    assert item["session"] == {"key": "s1", **info}
    assert item["flowkit_version"] and item["status"] == "open"
    assert item["extension"]["kind"] == "folder" and item["extension"]["extension"] == "sample@1.0.0"
    assert item["instance"] == "draft" and item["skill"] == "check" and item["project"] == str(sample.root)
    assert item["works"] == [{"instance": "draft", "work": "works.page"}]
    assert item["words"] == CASE["words"] and item["cause"] == "Wrong order."
    assert any(part["digest"] == sha256(b"Check").hexdigest() for part in item["texts"])
    assert item["commands"][-1]["code"] == "unknown_skill"
    assert item["files"] == [{"copy": 1, "path": "example.md"}]
    assert "Owner's first" not in repr(item)
    assert sample.ok("feedback.show", id="1", file=1)["text"] == "Owner's first example\n"
    assert sample.ok("feedback.show", id="1", file=1.0)["text"] == "Owner's first example\n"
    sample.fails("feedback.show", "attachment_not_found", id="1", file=2)
    sample.fails("feedback.show", "schema_validation", id="1", file=1.5)
    assert sample.ok("feedback.list", target="sample")["extension"]["extension"] == "sample@1.0.0"
    assert sample.ok("feedback.list", target="flowkit")["remarks"] == []
    sample.ok("uninstall", extension="sample")
    result = api.dispatch("feedback.list", {"target": "sample"})
    assert result["remarks"][0]["id"] == "1" and "extension" not in result
    assert api.dispatch("feedback.show", {"id": "1"}) == item


def test_feedback_uses_the_confirmed_release_after_installation_changes(sample, make_extension):
    token = sample.ok("open", address="ext:sample.check")["token"]
    sample.ok("ack", token=token)
    sample.ok("install", source=str(make_extension("second", version="2.0.0", feedback="New address")))
    sample.ok("open", address="ext:sample.check")  # The new answer has not been acknowledged.
    first = sample.ok("feedback.add", **CASE)
    old = sample.ok("feedback.show", id=first["id"])
    assert old["extension"]["extension"] == "sample@1.0.0"
    assert old["extension"]["kind"] == "folder" and "feedback" not in old["extension"]
    assert any(part["extension"] == "sample@1.0.0" for part in old["texts"])
    assert sample.ok("feedback.list", target="sample")["extension"]["extension"] == "sample@2.0.0"
    assert sample.ok("feedback.report", id=first["id"])["text"].startswith("Feedback on sample@1.0.0")
    newer = {"other": {"description": "Replacement", "instructions": "instructions/check.md"}}
    sample.ok("install", source=str(make_extension("third", version="3.0.0", skills=newer)))
    second = sample.ok("feedback.add", target="sample", skill="check", **CASE)
    assert sample.ok("feedback.show", id=second["id"])["extension"] == old["extension"]
    other = sample.ok("feedback.add", skill="other", **CASE)
    assert sample.ok("feedback.show", id=other["id"])["extension"]["extension"] == "sample@3.0.0"
    sample.fails("feedback.add", "unknown_skill", skill="unknown", **CASE)
    sample.ok("uninstall", extension="sample@1.0.0")
    for replaced in (False, True):
        if replaced:
            sample.ok("install", source=str(make_extension("new-source", feedback="Different address")))
        saved = sample.ok("feedback.add", **CASE)
        item = sample.ok("feedback.show", id=saved["id"])
        assert item["extension"] == {"extension": "sample@1.0.0", "kind": "unavailable"}
        assert item["skill"] == "check"
        assert "sample@1.0.0" in sample.ok("feedback.report", id=saved["id"])["text"]


def test_lost_implicit_instance_keeps_only_the_confirmed_context(sample):
    sample.ok("connect", extension="sample", folder="draft")
    sample.ok("ack", token=sample.ok("open", address="draft.check")["token"])
    sample.ok("uninstall", extension="sample")
    for given in ({}, {"target": "sample"}, {"target": "flowkit"}):
        saved = sample.ok("feedback.add", **given, **CASE)
        item = sample.ok("feedback.show", id=saved["id"])
        assert item["instance"] == "draft" and item["skill"] == "check"
        assert item["extension"] == {"extension": "sample@1.0.0", "kind": "unavailable"}
    sample.fails("feedback.add", "broken_instance", instance="draft", **CASE)
    sample.fails("feedback.add", "unknown_instance", instance="absent", **CASE)
    sample.fails("feedback.add", "broken_instance", target="core", **CASE)
    sample.fails("feedback.add", "broken_instance", skill="other", **CASE)


def test_confirmed_external_skill_does_not_override_current_visibility(sample, make_extension):
    sample.ok("connect", extension="sample", folder="draft")
    sample.ok("install", source=str(make_extension("other", id="other")))
    token = sample.ok("open", address="ext:other.check", **{"from": "draft"})["token"]
    sample.ok("ack", token=token)
    sample.write("draft/instance.yaml", "format: 1\nextension: sample\nextensions: none\n")
    sample.fails("feedback.add", "not_visible", target="other", **CASE)
    sample.fails("feedback.add", "not_visible", target="other", instance="draft", skill="check", **CASE)
    sample.ok("feedback.add", target="flowkit", **CASE)
    assert sample.ok("feedback.show", id="1")["extension"] == {"extension": "other@1.0.0", "kind": "unavailable"}


def test_feedback_does_not_attribute_a_changed_working_source_to_an_opening(project, make_extension):
    folder = make_extension("project/method", feedback="Original address")
    project.ok("connect", extension=str(folder), folder="draft")
    project.ok("ack", token=project.ok("open", address="draft")["token"])
    project.ok("feedback.add", **CASE)
    assert project.ok("feedback.show", id="1")["extension"]["feedback"] == "Original address"
    make_extension("project/method", feedback="Another address")
    project.ok("feedback.add", instance="draft", target="sample", **CASE)
    item = project.ok("feedback.show", id="2")
    assert item["extension"] == {"extension": "sample@1.0.0", "kind": "unavailable"}


def test_current_source_is_masked_in_and_out_of_project(project, make_extension):
    token = "SYNTHETIC-DEMO-TOKEN"
    project.ok("config", key="search.http.key", value=token)
    project.ok("install", source=str(make_extension(feedback="https://example.org/?token=" + token)))
    project.ok("feedback.add", target="sample", **CASE)
    for result in (project.ok("feedback.show", id="1"), project.ok("feedback.list", target="sample"),
                   api.dispatch("feedback.list", {"target": "sample"})):
        assert result["extension"]["feedback"] == "https://example.org/?token=[secret]"
        assert token not in repr(result)


def test_report_omits_masked_versions(sample, monkeypatch):
    from flowkit.kernel.commands import feedback
    monkeypatch.setattr(feedback, "_version", lambda: "1.0.0")
    sample.ok("config", key="search.http.key", value="1.0.0")
    sample.ok("feedback.add", target="sample", skill="check", **CASE)
    item = sample.ok("feedback.show", id="1")
    assert item["flowkit_version"] == "[secret]" and item["extension"]["extension"] == "sample@[secret]"
    report = sample.ok("feedback.report", id="1")["text"]
    assert report.startswith("Feedback on sample\nSkill: check\n")
    assert "FlowKit " not in report and "[secret]" not in report and "1.0.0" not in report


def test_independent_projects_share_numbers_and_outcomes(project, tmp_path):
    other = tmp_path / "other"
    assert api.dispatch("init", {}, root=other, human=True)["ok"]
    first = project.ok("feedback.add", target="flowkit", **CASE)
    assert first["id"] == "1"
    assert api.dispatch("feedback.add", {"target": "core", **CASE}, session="other", root=other)["id"] == "2"
    assert [item["target"] for item in project.ok("feedback.list")["remarks"]] == ["flowkit", "core"]
    closed = api.dispatch("feedback.close", {"id": "1", "outcome": "fixed", "version": "2.0.1"}, root=other)
    assert closed["status"] == "closed"
    project.fails("feedback.close", "feedback_closed", id="1", outcome="author")
    assert project.ok("feedback.show", id="1")["version"] == "2.0.1"
    assert [item["id"] for item in project.ok("feedback.list")["remarks"]] == ["2"]
    assert [item["id"] for item in project.ok("feedback.list", all=True)["remarks"]] == ["1", "2"]


@pytest.mark.parametrize("outcome,extra", [("rejected", {"note": "Was deliberate"}), ("rule", {}), ("author", {})])
def test_close_validates_before_writing(project, outcome, extra):
    project.ok("feedback.add", target="flowkit", **CASE)
    for bad in ({"outcome": "rejected"}, {"outcome": "fixed"}, {"outcome": "rule", "version": "1.0.0"}):
        project.fails("feedback.close", "invalid_request", id="1", **bad)
    project.fails("feedback.close", "invalid_version", id="1", outcome="fixed", version="next")
    assert project.ok("feedback.show", id="1")["status"] == "open"
    project.ok("feedback.close", id="1", outcome=outcome, **extra)
    saved = project.ok("feedback.show", id="1")
    assert saved["outcome"] == outcome and saved["closed"] >= saved["time"]
    assert saved.get("note") == extra.get("note")


def test_only_the_named_examples_are_copied(project, user, tmp_path):
    project.write("safe", "abc")
    outside = tmp_path / "outside"
    outside.write_text("outside")
    (project.root / "link").symlink_to(outside)
    (project.root / "hard").hardlink_to(outside)
    project.write("large", "a" * 65537)
    project.write("binary", "a\0b")
    for path in (".secrets/key", ".git/config", ".flowkit/store.sqlite3", "../outside", str(outside), "link", "hard"):
        project.fails("feedback.add", "invalid_path", files=["safe", path], target="flowkit", **CASE)
    project.fails("feedback.add", "invalid_utf8", files=["binary"], target="flowkit", **CASE)
    project.fails("feedback.add", "file_too_large", files=["large"], target="flowkit", **CASE)
    project.fails("feedback.add", "missing_file", files=["absent"], target="flowkit", **CASE)
    project.fails("feedback.add", "schema_validation", files=[str(n) for n in range(9)], target="flowkit", **CASE)
    project.fails("feedback.add", "schema_validation", files=["safe", "safe"], target="flowkit", **CASE)
    project.fails("feedback.add", "invalid_request", files=["safe", "./safe"], target="flowkit", **CASE)
    assert not (user.data / "feedback").exists()
    assert project.ok("feedback.add", target="flowkit", files=["safe"], **CASE)["id"] == "1"


def test_mask_precedes_private_storage_and_no_free_text_goes_into_a_report(sample, user):
    sample.ok("connect", extension="sample", folder="draft")
    token = 'secret-"value"'
    other = "OTHER-PRIVATE-TOKEN"
    sample.write(".secrets/key", token)
    user.secrets.mkdir(parents=True, exist_ok=True)
    (user.secrets / "key").write_text(other)
    sample.write("owner-note.md", token + " " + json.dumps(token) + " " + other)
    sample.fails("open", "unknown_skill", address="draft.hidden")
    sample.ok("feedback.add", instance="draft", skill="check", files=["owner-note.md"], cause=token + other, **CASE)
    sample.ok("feedback.close", id="1", outcome="rejected", note=token)
    saved = (user.data / "feedback/sample/1.json").read_text()
    assert "secret-" not in saved and other not in saved
    assert sample.ok("feedback.show", id="1", file=1)["text"] == '[secret] "[secret]" [secret]'
    assert sample.ok("feedback.show", id="1")["note"] == "[secret]"
    report = sample.ok("feedback.report", id="1")["text"]
    assert "sample@1.0.0" in report and "Skill: check" in report and "unknown_skill" in report
    for private in [*CASE.values(), token, "owner-note", "draft", "[secret]", str(sample.root)]:
        assert private not in report


def test_private_storage_does_not_follow_links_or_trust_bad_data(project, user, tmp_path):
    project.fails("feedback.show", "feedback_not_found", id="1")
    project.fails("feedback.show", "schema_validation", id="../file")
    project.fails("feedback.list", "invalid_name", target="../../outside")
    project.ok("feedback.add", target="core", **CASE)
    path = user.data / "feedback/core/1.json"
    record = json.loads(path.read_text())
    path.write_text(json.dumps({**record, "ok": False}))
    project.fails("feedback.show", "invalid_feedback", id="1")
    path.write_text("{}")
    project.fails("feedback.show", "invalid_feedback", id="1")
    path.unlink()
    path.symlink_to(tmp_path / "outside")
    project.fails("feedback.show", "invalid_path", id="1")
    project.fails("feedback.close", "invalid_path", id="1", outcome="rule")
    assert not (tmp_path / "outside").exists()


def test_concurrent_recording_keeps_both_targets(project):
    def record(number):
        return api.dispatch("feedback.add", {**CASE, "target": "core" if number % 2 else "flowkit"},
                            root=project.root, session=f"s{number}")["id"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sorted(map(int, pool.map(record, range(8)))) == list(range(1, 9))


def test_history_is_local_bounded_and_masks_arguments(sample, user, monkeypatch):
    sample.ok("connect", extension="sample", folder="draft")
    sample.ok("open", address="draft.investigate", inputs={"question": "Personal text!"}, budget=10000, full=True)
    db = api.Kernel(sample.root, user).database
    rows = history.recent(db, "s1")
    assert rows[-1]["args"] == {"address": "[hidden]", "inputs": "[hidden]", "full": True, "budget": "[hidden]"}
    assert rows[-1]["ok"] and rows[-1]["duration_ms"] >= 0
    assert "Personal text!" not in repr(rows) and "draft" not in repr(rows)
    assert history.recent(db, "other") == []
    for _ in range(32):
        sample.fails("open", "unknown_instance", address="missing")
    kept = history.recent(db, "s1")
    assert len(kept) == 30 and all(row["code"] == "unknown_instance" for row in kept)
    later = history.time.time() + 8 * 86400
    monkeypatch.setattr(history.time, "time", lambda: later)
    assert history.recent(db, "s1") == []
    sample.ok("status")
    assert len(history.recent(db, "s1")) == 1


def test_feedback_requires_approval_and_history_does_not_change_results(project, user, monkeypatch):
    def failed(*args):
        raise api.KernelError("store_busy", "Busy")
    monkeypatch.setattr(history, "record", failed)
    project.ok("status")
    project.ok("feedback.add", target="flowkit", **CASE)
    project.ok("revoke")
    for command, args in [("add", {"target": "flowkit", **CASE}), ("list", {}), ("show", {"id": "1"}),
                          ("close", {"id": "1", "outcome": "rule"}), ("report", {"id": "1"})]:
        project.fails("feedback." + command, "project_not_approved", **args)
