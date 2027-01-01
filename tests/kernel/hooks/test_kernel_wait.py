"""``wait`` and ``changed``: noticing an edit and registering it when the file has a rule."""

import sqlite3
import threading
import time

import pytest

from flowkit.kernel import api
from flowkit.kernel.hooks.changelog import ChangeLog, Event
from flowkit.kernel.io.store import Store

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
    assert lab.ok("changed", path=given) == {"ok": True, "changed": False, "reports": [], "text": ""}
    lab.write("a/n.md", "two\n")
    result = told(lab, "s1", path=given)
    [report] = result["reports"]
    assert SHAPE - {"ok"} <= report.keys() and "timed_out" not in result
    assert (report["instance"], report["id"], report["edition"]) == ("a", "n", 2)
    assert "+two" in result["text"] and "Look again" in result["text"] and "edition 2" in result["text"]
    assert lab.ok("changed", path=given)["changed"] is False


def test_changed_leaves_other_files_alone(lab, note, tmp_path):
    note("n.md")
    lab.write("a/n.md", "two\n")
    for path in ("a/n.md", "a/new.md", "outside.md", str(tmp_path / "elsewhere/x.md")):
        assert lab.ok("changed", path=path)["changed"] is False
    assert lab.yaml("a/map.yaml")["files"]["n.md"]["edition"] == 1


def test_changed_finds_the_nearest_instance(lab, note):
    lab.ok("connect", extension="sample", folder="a/inner")
    address = lab.addresses()["a/inner"]
    lab.write("a/inner/n.md", "one\n")
    lab.ok("register", instance=address, paths=["n.md"], type="report")
    lab.write("a/inner/n.md", "two\n")
    assert lab.ok("changed", path="a/inner/n.md")["reports"][0]["instance"] == address


def test_an_operation_result_reaches_the_message(lab, note):
    note("n.md", rule={"operation": "react"})
    lab.write("a/n.md", "edit\n")
    result = told(lab, "s1")
    [effect] = result["reports"][0]["effects"]
    assert effect["result"]["seen"]["event"] == "accepted" and "n.md" in effect["registered"]
    assert "The operation `react` ran" in result["text"]
    assert lab.ok("changed", path="a/n.md")["changed"] is False


def told(lab, session, command="changed", *, path="a/n.md", **args):
    """Run a command in a session of its own, confirm the answer as a wrapper does, and return the result."""
    result = api.dispatch(command, {"path": path} if command == "changed" else args, session=session, root=lab.root)
    assert result["ok"], result
    if "token" in result:
        confirmed = api.dispatch("ack", {"token": result.pop("token")}, session=session, root=lab.root)
        assert confirmed["acknowledged"] is True
    return result


def test_an_answer_that_was_not_confirmed_comes_again(lab, note):
    note("n.md", rule="notify")
    lab.write("a/n.md", "two\n")
    waiting = {"instance": "a", "paths": ["n"], "timeout": 0.4}
    lost = [lab.ok("changed", path="a/n.md"), lab.ok("wait", instance="a", timeout=0.4), lab.ok("wait", **waiting)]
    assert all(answer["changed"] and "+two" in answer["text"] for answer in lost)
    assert lab.yaml("a/map.yaml")["files"]["n.md"]["edition"] == 2, "It is registered once all the same"
    assert api.dispatch("ack", {"token": lost[1]["token"]}, session="other", root=lab.root)["acknowledged"] is False
    assert lab.ok("ack", token=lost[1]["token"])["acknowledged"] is True
    assert lab.ok("ack", token=lost[1]["token"])["acknowledged"] is False
    assert lab.ok("wait", **waiting)["timed_out"] is True and not lab.ok("changed", path="a/n.md")["changed"]


def test_every_bound_session_is_told_once(lab, note):
    note("n.md", rule={"operation": "react"})
    for session in ("one", "two"):
        told(lab, session, "follow", instance="a")
    told(lab, "three", "open", address="a")
    lab.write("a/n.md", "two\n")
    first, second = told(lab, "one"), told(lab, "two")
    assert first["changed"] and second == first and first["reports"][0]["effects"][0]["result"]["run"] == 1
    assert [told(lab, session)["changed"] for session in ("one", "two", "three")] == [False, False, False]
    assert lab.yaml("a/map.yaml")["files"]["n.md"]["edition"] == 2  # registered once


def test_edits_a_session_missed_come_together(lab, note):
    note("n.md", rule={"hint": "Look again"})
    for session in ("one", "two"):
        told(lab, session, "follow", instance="a")
    for text in ("two\n", "three\n"):
        lab.write("a/n.md", text)
        assert told(lab, "one")["changed"]
    lab.write("a/n.md", "four\n")
    result = told(lab, "two")
    assert [report["edition"] for report in result["reports"]] == [2, 3, 4]
    assert all(line in result["text"] for line in ("+two", "+three", "+four"))
    assert [report["edition"] for report in told(lab, "one")["reports"]] == [4]


def test_a_session_is_not_told_about_what_was_before_it(lab, note):
    note("n.md", rule="notify")
    lab.write("a/n.md", "two\n")
    assert told(lab, "one", "follow", instance="a")["bound"] and told(lab, "one")["changed"]
    told(lab, "late", "follow", instance="a")
    assert not told(lab, "late")["changed"]


def test_wait_and_changed_report_the_same_edit(lab, note):
    note("n.md", rule="notify")
    told(lab, "hook", "follow", instance="a")
    timer = later(lambda: lab.write("a/n.md", "two\n"))
    waited = told(lab, "waiting", "wait", instance="a", paths=["n"], timeout=20)
    timer.join()
    [report] = told(lab, "hook")["reports"]
    assert waited.pop("timed_out") is False and waited.pop("ok") and report == waited
    assert not told(lab, "waiting")["changed"]


def test_wait_reports_what_another_session_noticed_first(lab, note):
    note("n.md", rule={"operation": "react"})

    def edit():
        lab.write("a/n.md", "two\n")
        assert not told(lab, "hook")["changed"], "it is bound to nothing, but registers the edit for the others"

    timer = later(edit)
    result = told(lab, "waiting", "wait", instance="a", paths=["n"], timeout=20)
    timer.join()
    assert result["effects"][0]["result"]["run"] == 1 and "+two" in result["diff"]
    edit_again = told(lab, "waiting", "wait", instance="a", paths=["n"], timeout=0.4)
    assert edit_again["timed_out"] is True


def test_an_edit_between_two_waits_is_not_missed(lab, note):
    note("n.md", rule="notify")
    told(lab, "waiting", "wait", instance="a", paths=["n"], timeout=0.1)
    lab.write("a/n.md", "two\n")
    told(lab, "hook")
    result = told(lab, "waiting", "wait", instance="a", paths=["n"], timeout=20)
    assert result["changed"] and "+two" in result["diff"]


def test_wait_ends_when_somebody_else_registered_a_move(lab, note):
    note("n.md", rule="notify")

    def move():
        (lab.root / "a/n.md").rename(lab.root / "a/moved.md")
        lab.ok("check", instance="a")

    timer = later(move)
    result = told(lab, "waiting", "wait", instance="a", paths=["n"], timeout=20)
    timer.join()
    assert (result["changed"], result["path"], result["previous_path"]) == (True, "moved.md", "n.md")


def test_edits_of_agents_are_news_only_to_those_bound(lab, note):
    note("n.md", rule="notify")
    told(lab, "two", "watchlist")
    told(lab, "three", "follow", instance="a")
    lab.write("a/n.md", "two\n")
    lab.ok("register", instance="a", paths=["n.md"])
    assert [told(lab, session)["changed"] for session in ("s1", "two", "three")] == [False, False, True]


def test_the_first_changed_leaves_the_edit_for_an_explicit_wait(lab, note):
    note("n.md", rule="notify")
    lab.write("a/n.md", "two\n")
    changed = told(lab, "new-session")
    assert not changed["changed"] and changed["reports"] == []
    answer = told(lab, "new-session", "wait", instance="a", paths=["n"], timeout=1)
    assert answer["changed"] and not answer["timed_out"] and answer["edition"] == 2
    assert told(lab, "new-session", "wait", instance="a", paths=["n"], timeout=0.1)["timed_out"]


def test_old_events_are_pruned(lab, note, monkeypatch):
    note("n.md", rule="notify")
    log = ChangeLog(Store(lab.root))

    def add(number):
        log.add(Event("a", "note", "n.md", "n", {"number": number}))
    for number in range(505):
        add(number)
    unseen = log.unseen("two", "a", "n.md", None)
    assert [item["number"] for item in unseen.values()] == list(range(5, 505))
    assert log.acknowledge("two", log.prepare("two", unseen))
    now = time.time()
    monkeypatch.setattr("flowkit.kernel.hooks.changelog.time.time", lambda: now + 2 * 24 * 3600)
    add("new")
    unseen = log.unseen("three", "a", "n.md", None)
    assert list(unseen.values()) == [{"number": "new"}] and log.acknowledge("three", log.prepare("three", unseen))
    with sqlite3.connect(lab.root / ".flowkit/store.sqlite3") as db:
        assert db.execute("SELECT COUNT(*) FROM change_seen").fetchone() == (1,)


def cancel_when(ready):
    """Run ``wait`` for the session s2 and give it up as soon as ``ready`` says so."""
    def run(lab):
        return api.dispatch("wait", {"instance": "a", "paths": ["n.md"], "timeout": 20}, session="s2", root=lab.root,
                            cancelled=ready)
    return run


def test_a_cancelled_wait_ends_and_takes_nothing(lab, note):
    note("n.md", rule="notify")
    started = time.monotonic()
    gone = threading.Event()
    timer = later(gone.set, 0.3)
    result = cancel_when(gone.is_set)(lab)
    timer.join()
    assert result["error"]["code"] == "cancelled" and time.monotonic() - started < 10
    lab.write("a/n.md", "two\n")
    assert cancel_when(lambda: True)(lab)["error"]["code"] == "cancelled"
    assert lab.ok("read", instance="a", ref="n")["status"] == "changed"


def test_an_edit_registered_by_a_cancelled_wait_is_told_again(lab, note):
    note("n.md", rule="notify")
    lab.write("a/n.md", "two\n")

    def registered():
        # The call is given up while the edit is being registered.
        return lab.yaml("a/map.yaml")["files"]["n.md"]["edition"] == 2

    assert cancel_when(registered)(lab)["error"]["code"] == "cancelled"
    assert lab.yaml("a/map.yaml")["files"]["n.md"]["edition"] == 2
    told = cancel_when(lambda: False)(lab)
    assert told["ok"] and told["changed"] is True and "+two" in told["diff"]


def test_a_cancelled_wait_leaves_what_others_registered_unseen(lab, note):
    note("n.md", rule="notify")
    api.dispatch("watchlist", {}, session="s2", root=lab.root)
    lab.write("a/n.md", "two\n")
    assert lab.ok("wait", instance="a", paths=["n.md"], timeout=20)["changed"] is True
    assert cancel_when(lambda: True)(lab)["error"]["code"] == "cancelled"
    assert "+two" in cancel_when(lambda: False)(lab)["diff"]


def test_a_cancelled_open_takes_nothing_with_it(lab, note):
    note("t.md", type="tracked")
    lab.write("a/t.md", "two\n")
    result = api.dispatch("open", {"address": "a"}, session="s2", root=lab.root, cancelled=lambda: True)
    assert result["error"]["code"] == "cancelled"
    assert "The operation `react` ran" in lab.ok("open", address="a")["text"]
