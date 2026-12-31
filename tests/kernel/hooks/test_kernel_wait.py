"""``wait`` and ``changed``: noticing an edit and registering it when the file has a rule."""

import threading
import time

import pytest

SHAPE = {"ok", "changed", "instance", "id", "edition", "diff", "effects", "text"}


def later(action, seconds=0.5):
    timer = threading.Timer(seconds, action)
    timer.start()
    return timer


def test_wait_returns_when_another_thread_edits_a_file(lab, note):
    note("n.md", rule="notify")
    note("m.md", rule="notify")
    timer = later(lambda: lab.write("a/n.md", "two\n"))
    started = time.monotonic()
    result = lab.ok("wait", instance="a", paths=["m.md", "n"], timeout=20)
    timer.join()
    assert time.monotonic() - started < 10
    assert SHAPE <= result.keys() and result["timed_out"] is False and result["changed"] is True
    assert (result["instance"], result["id"], result["path"], result["edition"]) == ("a", "n", "n.md", 2)
    assert "+two" in result["diff"] and "+two" in result["text"] and result["registered"] is True
    assert [effect["event"] for effect in result["effects"]] == ["accepted"]
    assert lab.ok("read", instance="a", ref="n")["status"] == "unchanged"


def test_wait_ends_with_the_time(lab, note):
    note("n.md", rule="notify")
    result = lab.ok("wait", instance="a", paths=["n.md"], timeout=0.4)
    assert result["timed_out"] is True and result["changed"] is False and result["effects"] == []
    assert result["id"] is None and result["diff"] is None and "0.4 seconds" in result["text"]


def test_a_save_that_changes_nothing_does_not_end_the_wait(lab, note):
    note("n.md", rule="notify")
    timer = later(lambda: lab.write("a/n.md", "one\n"), 0.2)
    assert lab.ok("wait", instance="a", paths=["n.md"], timeout=1.5)["timed_out"] is True
    timer.join()


def test_wait_notices_an_edit_made_before_it(lab, note):
    note("n.md")
    lab.write("a/n.md", "two\n")
    result = lab.ok("wait", instance="a", paths=["n.md"], timeout=20)
    assert result["changed"] is True and result["registered"] is False and result["edition"] == 1
    assert "`register a n.md`" in result["text"] and result["effects"] == []
    assert lab.ok("read", instance="a", ref="n")["status"] == "changed"


def test_wait_reports_an_edit_that_somebody_registered_first(lab, note):
    note("n.md", rule="notify")

    def edit():
        lab.write("a/n.md", "two\n")
        lab.ok("register", instance="a", paths=["n.md"])

    timer = later(edit)
    result = lab.ok("wait", instance="a", paths=["n.md"], timeout=20)
    timer.join()
    assert result["changed"] is True and result["edition"] == 2 and "+two" in result["diff"]


def test_wait_ends_when_the_note_was_forgotten(lab, note):
    note("n.md", rule="notify")

    def forget():
        lab.ok("forget", instance="a", note="n")
        lab.write("a/n.md", "two\n")

    timer = later(forget)
    lab.fails("wait", "not_registered", instance="a", paths=["n.md"], timeout=20)
    timer.join()


def test_wait_reports_a_deleted_file(lab, note):
    note("n.md", rule="notify")
    timer = later((lab.root / "a/n.md").unlink)
    result = lab.ok("wait", instance="a", paths=["n.md"], timeout=20)
    timer.join()
    assert result["changed"] is True and result["missing"] is True and result["diff"] is None
    assert "`revert a n`" in result["text"]


@pytest.mark.parametrize(("code", "changes"), [
    ("not_registered", {"paths": ["none.md"]}), ("unknown_instance", {"instance": "none"}),
    ("schema_validation", {"timeout": 3601}), ("schema_validation", {"timeout": 0}),
    ("schema_validation", {"paths": []}),
])
def test_what_wait_refuses(lab, note, code, changes):
    note("n.md")
    lab.fails("wait", code, **{"instance": "a", "paths": ["n.md"], "timeout": 1, **changes})


@pytest.mark.parametrize("absolute", [True, False])
def test_changed_registers_a_watched_file(lab, note, absolute):
    note("n.md", rule={"hint": "Look again"})
    given = f"{lab.root}/a/n.md" if absolute else "a/n.md"
    same = lab.ok("changed", path=given)
    assert (same["changed"], same["id"], same["text"], same["effects"]) == (False, "n", "", [])
    lab.write("a/n.md", "two\n")
    result = lab.ok("changed", path=given)
    assert SHAPE <= result.keys() and "timed_out" not in result
    assert (result["changed"], result["instance"], result["id"], result["edition"]) == (True, "a", "n", 2)
    assert "+two" in result["text"] and "Look again" in result["text"] and "edition 2" in result["text"]
    assert lab.ok("changed", path=given)["changed"] is False


def test_changed_leaves_other_files_alone(lab, note, tmp_path):
    note("n.md")
    lab.write("a/n.md", "two\n")
    result = lab.ok("changed", path="a/n.md")
    assert result["changed"] is True and result["registered"] is False and result["edition"] == 1
    for path in ("a/new.md", "outside.md", str(tmp_path / "elsewhere/x.md")):
        result = lab.ok("changed", path=path)
        assert result["changed"] is False and result["id"] is None and result["text"] == ""


def test_changed_finds_the_nearest_instance(lab, note):
    lab.ok("connect", extension="sample", folder="a/inner")
    address = lab.addresses()["a/inner"]
    lab.write("a/inner/n.md", "one\n")
    lab.ok("register", instance=address, paths=["n.md"], type="report")
    lab.write("a/inner/n.md", "two\n")
    assert lab.ok("changed", path="a/inner/n.md")["instance"] == address


def test_an_operation_result_reaches_the_message(lab, note):
    note("n.md", rule={"operation": "react"})
    lab.write("a/n.md", "edit\n")
    result = lab.ok("changed", path="a/n.md")
    [effect] = result["effects"]
    assert effect["result"]["seen"]["event"] == "accepted" and "n.md" in effect["registered"]
    assert "The operation `react` ran" in result["text"]
    assert lab.ok("changed", path="a/n.md")["changed"] is False
