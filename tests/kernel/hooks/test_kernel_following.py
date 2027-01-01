"""What reaches a session without a question: only what it follows, carries or wrote itself."""

from __future__ import annotations

import sqlite3
import threading
import time

import pytest

from flowkit.kernel import api

GO_ON = "tell the person about it in one line and go on with your current task."


class Session:
    """One agent conversation in the project of a workspace."""

    def __init__(self, lab, key: str) -> None:
        self.lab, self.key = lab, key

    def call(self, command: str, **args) -> dict:
        return api.dispatch(command, args, session=self.key, root=self.lab.root)

    def ok(self, command: str, **args) -> dict:
        result = self.call(command, **args)
        assert result["ok"], result
        return result

    def hears(self, path: str = "flowkit.yaml", command: str = "changed", **args) -> list[dict]:
        """What is pushed to the session after something was saved, confirmed as a wrapper does."""
        result = self.ok(command, **(args or {"path": path}))
        self.text = result["text"]
        if "token" in result:
            assert self.ok("ack", token=result["token"])["acknowledged"]
        return result["reports"]

    def register(self, path: str, text: str, instance: str = "a", **fields) -> dict:
        # As a plugin does before an edit: what is unchanged now will be the edit of this session.
        self.ok("note-status", path=f"{instance}/{path}", before_edit=True)
        self.lab.write(f"{instance}/{path}", text)
        return self.ok("register", instance=instance, paths=[path], **fields)

    def watches(self) -> set[str]:
        """The watched paths relative to the project, without the file that signals news."""
        result = self.ok("watchlist", all=True)
        found = {*(item["path"] for item in result["paths"]), *result["declared_in"]}
        return {path.removeprefix(f"{self.lab.root}/") for path in found if "/.flowkit/signals/" not in path}

    def signal(self) -> str:
        """The content of the file that wakes the session."""
        [path] = [path for path in self.ok("watchlist")["declared_in"] if "/.flowkit/signals/" in path]
        return self.lab.read(path.removeprefix(f"{self.lab.root}/"))


@pytest.fixture
def one(lab):
    return Session(lab, "one")


@pytest.fixture
def two(lab):
    return Session(lab, "two")


@pytest.fixture
def program(lab):
    """A program that works in the project under its own key."""
    return Session(lab, "program:a.fetch")


def ruled(lab, folder: str, rule) -> None:
    """Make a folder of ``a`` whose files have a change rule."""
    (lab.root / "a" / folder).mkdir(exist_ok=True)
    lab.ok("describe", instance="a", note=folder, about="Something", on_change=rule)


# Nothing binds a session by itself.


def test_looking_around_binds_a_session_to_nothing(lab, note, one, program):
    note("n.md", rule="notify")
    ruled(lab, "inbox", "notify")
    for command, args in (("open", {}), ("open", {"address": "a"}), ("open", {"address": "a.do"}),
                          ("read", {"instance": "a", "ref": "n"}), ("search", {"query": "one"}),
                          ("map", {"instance": "a"}),
                          ("check", {"instance": "a"}), ("notices", {"instance": "a"}), ("state", {"instance": "a"})):
        one.ok(command, **args)
    before = one.signal()
    lab.write("a/n.md", "two\n")
    program.register("inbox/m.md", "mail\n")
    program.ok("set", instance="a", target="works.x", changes=["title=X"])
    assert one.hears("a/n.md") == [] and one.hears("a/map.yaml") == [] and one.text == ""
    assert one.watches() == set() and one.ok("follow")["bound"] == [] and one.signal() == before
    refused = one.call("wait", timeout=5)["error"]
    assert refused["code"] == "nothing_followed" and "`follow <instance>`" in refused["message"]


# Following an instance.


def test_a_follower_hears_of_changes_by_others(lab, note, one, two):
    note("n.md", rule={"hint": "Look again"})
    note("plain.md")
    assert one.ok("follow", instance="a")["bound"] == [{"instance": "a", "why": "follow"}]
    lab.write("a/n.md", "two\n")
    lab.write("a/plain.md", "two\n")
    [report] = one.hears("a/n.md")
    assert (report["id"], report["edition"], report["registered"]) == ("n", 2, True)
    assert "+two" in one.text and "Look again" in one.text and one.text.endswith(GO_ON)
    two.ok("accept", instance="a", notes=["plain"])
    two.register("n.md", "three\n")
    two.register("plain.md", "three\n")
    assert [item["id"] for item in one.hears()] == ["n"] and one.hears() == []
    one.register("n.md", "four\n")
    assert one.hears() == [], "never to the one that made it"
    assert [item["edition"] for item in two.hears()] == [4], "it wrote the note itself, so it hears of the answer"


def test_a_follower_hears_only_of_its_instance(lab, note, one, two):
    note("n.md", instance="b", rule="notify")
    one.ok("follow", instance="a")
    two.register("n.md", "two\n", instance="b")
    assert one.hears() == []


def test_unfollow_ends_everything_in_the_instance(lab, note, one, two):
    one.register("q.md", "?\n")
    one.ok("describe", instance="a", note="q", on_change="notify")
    one.ok("set", instance="a", target="works.x", changes=["title=X", "status=active"])
    one.ok("follow", instance="a")
    assert {item["why"] for item in one.ok("follow")["bound"]} == {"follow", "work", "wrote"}
    assert one.ok("unfollow", instance="a") == {"ok": True, "changed": True, "bound": []}
    two.register("q.md", "!\n")
    two.ok("set", instance="a", target="works.y", changes=["title=Y"])
    assert one.hears() == [] and one.ok("unfollow", instance="a")["changed"] is False


def test_a_new_file_reaches_followers_registered_or_only_saved(lab, one, two, program):
    ruled(lab, "inbox", {"hint": "Answer it"})
    lab.write("a/inbox/old.md", "old\n")
    one.ok("follow", instance="a")
    assert one.hears() == [], "what was there before is no news"
    program.register("inbox/registered.md", "mail\n")
    lab.write("a/inbox/deep/saved.md", "mail\n")
    lab.write("a/elsewhere/other.md", "no rule here\n")
    first, second = one.hears()
    assert (first["id"], first["new"], first["registered"]) == ("registered", True, True)
    assert (second["path"], second["new"], second["registered"]) == ("inbox/deep/saved.md", True, False)
    assert "`register a inbox/deep/saved.md`" in one.text and one.text.count("Answer it") == 2
    assert two.hears() == [] and one.hears() == []
    two.ok("follow", instance="a")
    program.ok("register", instance="a", paths=["inbox/deep/saved.md"])
    assert one.hears() == [], "it was told already"
    (lab.root / "a/inbox/old.md").unlink()
    one.hears()
    lab.write("a/inbox/old.md", "again\n")
    assert [item["path"] for item in one.hears()] == ["inbox/old.md"]


def test_files_from_before_the_rule_of_their_folder_are_no_news(lab, one):
    lab.write("a/inbox/old.md", "old\n")
    one.ok("follow", instance="a")
    ruled(lab, "inbox", "notify")
    assert one.hears() == []
    lab.write("a/inbox/new.md", "new\n")
    assert [item["path"] for item in one.hears()] == ["inbox/new.md"]


def test_the_entry_says_how_to_follow_where_events_are_likely(lab, note, one):
    note("n.md")
    assert "`follow a`" not in one.ok("open", address="a")["text"]
    lab.ok("describe", instance="a", note="n", on_change="notify")
    assert "`follow a`" in one.ok("open", address="a", full=True)["text"]
    one.ok("follow", instance="a")
    assert "`follow a`" not in one.ok("open", address="a", full=True)["text"]


def test_a_follower_hears_of_works(lab, one, two):
    two.ok("set", instance="a", target="works.old", changes=["title=Old"])
    one.ok("follow", instance="a")
    two.ok("set", instance="a", target="works.x", changes=["title=Fix it", "question=Why?"])
    two.ok("set", instance="a", target="works.x", changes=["now=Looking", "status=active"])
    two.ok("set", instance="a", target="works.x", changes=["status=done", "outcome=It was the cable"])
    created, changed, closed = one.hears()
    assert (created["work"], created["event"], created["instance"]) == ("works.x", "new", "a")
    assert changed["fields"] == {"status": "active", "now": "Looking"}
    assert (closed["event"], closed["status"]) == ("closed", "done")
    assert "Work `works.x` of `a` (Fix it) is new.\n- status: open\n- question: Why?" in one.text
    assert "is done: It was the cable" in one.text
    one.ok("set", instance="a", target="works.mine", changes=["title=Mine"])
    assert one.hears() == [] and two.hears() == []


def test_a_state_file_edited_by_hand_counts_as_somebody_elses(lab, one):
    one.ok("follow", instance="a")
    one.ok("set", instance="a", target="works.x", changes=["title=X"])
    path = "a/state/works.yaml"
    lab.write(path, lab.read(path).replace("title: X", "title: Y"))
    # The own change that comes next does not hide it.
    one.ok("set", instance="a", target="works.x", changes=["now=Busy"])
    [report] = one.hears(path)
    assert report["fields"] == {"title": "Y"}


def test_a_damaged_instance_keeps_no_news_of_others_back(lab, note, one, two):
    note("n.md", rule="notify")
    for instance in ("a", "b"):
        one.ok("follow", instance=instance)
    two.register("n.md", "two\n")
    lab.write("b/map.yaml", "folders: [")
    lab.write("b/state/works.yaml", "works: [")
    assert [item["id"] for item in one.hears("b/map.yaml")] == ["n"]
    assert one.watches() and one.hears() == []


# Carrying a work.


@pytest.fixture
def carrying(lab, note, one):
    """The session ``one`` carries a work with two materials, one of another instance."""
    note("plan.md")
    note("far.md", instance="b")
    one.ok("set", instance="a", target="works.x", changes=["title=X", "status=active", "materials=[plan, 'b:far']"])
    one.ok("set", instance="a", target="works.other", changes=["title=Other"])
    return one


def test_the_carrier_hears_of_its_work_and_materials(lab, carrying, two):
    assert carrying.ok("follow")["bound"] == [{"instance": "a", "why": "work", "work": "works.x"}]
    two.ok("set", instance="a", target="works.x", changes=["now=By another one"])
    two.ok("set", instance="a", target="works.other", changes=["now=No matter"])
    two.register("plan.md", "two\n")
    two.register("far.md", "two\n", instance="b")
    work, plan, far = carrying.hears()
    assert (work["work"], work["fields"]) == ("works.x", {"now": "By another one"})
    assert (plan["id"], far["instance"]) == ("plan", "b")
    assert not plan["watched"] and not far["watched"], "No rule applies to them"
    lab.write("b/far.md", "by the owner\n")
    [saved] = carrying.hears("b/far.md")
    assert saved["registered"] is False and "+by the owner" in carrying.text
    assert carrying.hears("b/far.md") == [] and two.hears() == []


def change(session, *changes) -> None:
    """Look at the work ``x`` and change it, as an agent does."""
    session.ok("state", instance="a", target="works.x")
    session.ok("set", instance="a", target="works.x", changes=list(changes))


def test_a_work_binds_until_it_ends(lab, carrying, two):
    change(two, "status=paused")
    change(two, "now=Later")
    assert [item["fields"] for item in carrying.hears()] == [{"status": "paused"}], "the end itself is told"
    assert carrying.ok("follow")["bound"] == [] and carrying.watches() == set()
    change(carrying, "status=active")
    change(two, "status=done", "outcome=Ready")
    assert [item["event"] for item in carrying.hears()] == ["closed"]
    assert carrying.ok("follow")["bound"] == []


@pytest.mark.parametrize("edits", [[], ["now=New plan"]])
def test_an_explicit_takeover_tells_each_previous_carrier_once(lab, carrying, two, edits):
    other = Session(lab, "other")
    follower = Session(lab, "follower")
    carrying.ok("follow", instance="a")
    follower.ok("follow", instance="a")
    two.ok("open", address="a.do", work="x")
    assert len(carrying.hears()) == len(follower.hears()) == 1

    change(other, "status=active", *edits)
    assert other.ok("follow")["bound"] == [{"instance": "a", "why": "work", "work": "works.x"}]
    assert carrying.ok("follow")["bound"] == [{"instance": "a", "why": "follow"}]
    assert two.ok("follow")["bound"] == []

    expected = {"now": "New plan"} if edits else {}
    first = carrying.ok("changed", path="a/state/works.yaml")
    [report] = first["reports"]
    assert report["taken_over"] is True and report["fields"] == expected
    assert "taken over by another session" in report["text"]
    assert two.hears(command="wait", instance="a", timeout=1) == [report]
    assert carrying.ok("changed", path="a/state/works.yaml")["reports"] == [report]
    assert not follower.ok("ack", token=first["token"])["acknowledged"]
    assert carrying.ok("ack", token=first["token"])["acknowledged"]
    assert carrying.hears() == [] and other.hears() == []

    public = follower.hears()
    if edits:
        [edit] = public
        assert edit["fields"] == expected and "taken_over" not in edit
    else:
        assert public == []
    change(other, "status=active")
    assert carrying.hears() == [] and two.hears() == [] and follower.hears() == []


@pytest.mark.parametrize("follows", [False, True])
def test_closing_preserves_unconfirmed_material_news_in_order(lab, carrying, two, follows):
    if follows:
        carrying.ok("describe", instance="a", note="plan", on_change="notify")
        carrying.ok("follow", instance="a")
    two.register("plan.md", "revised plan\n")
    two.register("far.md", "revised elsewhere\n", instance="b")
    first = carrying.ok("changed", path="flowkit.yaml")
    assert [item["id"] for item in first["reports"]] == ["plan", "far"]

    change(two, "status=done", "outcome=Ready")
    assert all(item["why"] != "work" for item in carrying.ok("follow")["bound"])
    two.register("far.md", "after closure\n", instance="b")
    after = carrying.ok("wait", instance="a", timeout=1)
    assert after["reports"][:-1] == first["reports"]
    assert after["reports"][-1]["event"] == "closed"
    assert Session(lab, "stranger").hears() == [] and two.hears() == []
    assert carrying.ok("ack", token=first["token"])["acknowledged"]
    assert [item["event"] for item in carrying.hears()] == ["closed"]
    assert carrying.ok("ack", token=after["token"])["acknowledged"]
    assert carrying.hears() == []


def test_closing_preserves_material_news_already_in_an_old_database(lab, carrying, two):
    two.register("far.md", "revised elsewhere\n", instance="b")
    with sqlite3.connect(lab.root / ".flowkit/store.sqlite3") as database:
        database.execute("DROP TABLE change_kept")
        database.execute("DROP TABLE change_note_names")
        database.execute("UPDATE areas SET version = 3 WHERE name = 'changes'")
    change(two, "status=done", "outcome=Ready")
    material, closing = carrying.hears()
    assert material["instance"] == "b" and material["id"] == "far"
    assert closing["event"] == "closed"
    assert carrying.hears() == []


@pytest.mark.parametrize("old_database", [False, True])
def test_closing_keeps_the_original_report_of_a_material_handed_over(lab, note, one, two, old_database):
    ruled(lab, "plans", {"hint": "Keep the original reason"})
    note("plans/plan.md")
    note("other/plan.md", "A different plan\n", instance="b")
    one.ok("set", instance="a", target="works.x", changes=["title=X", "status=active", "materials=[plan]"])
    source, target = Session(lab, "source"), Session(lab, "target")
    source.ok("follow", instance="a")
    target.ok("follow", instance="b")
    two.register("plans/plan.md", "revised plan\n")
    first = one.ok("changed", path="a/plans/plan.md")
    [original] = first["reports"]
    assert (original["instance"], original["id"], original["edition"]) == ("a", "plan", 2)
    assert "+revised plan" in original["diff"]
    assert original["effects"][0]["hint"] == "Keep the original reason"
    if old_database:
        with sqlite3.connect(lab.root / ".flowkit/store.sqlite3") as database:
            database.execute("DROP TABLE change_note_names")
            database.execute("UPDATE areas SET version = 4 WHERE name = 'changes'")

    (lab.root / "a/plans/plan.md").rename(lab.root / "b/plan.md")
    assert two.ok("register", instance="b", paths=["."])["crossed"] == [
        {"from": "a:plan", "to": "b:plan-2", "path": "b/plan.md"}]
    state = two.ok("state", instance="a", target="works.x")["state"]["works.x"]
    assert state["materials"] == ["b:plan-2"]
    assert [item for item in source.hears() if "id" in item] == [original]
    assert target.hears() == [] and Session(lab, "stranger").hears() == []
    assert one.ok("changed", path="flowkit.yaml")["reports"][0] == original
    change(two, "status=done", "outcome=Ready")
    replay = one.ok("wait", instance="a", timeout=1)
    material, rewrite, closed = replay["reports"]
    assert material == original
    assert rewrite["fields"] == {"materials": ["b:plan-2"]} and closed["event"] == "closed"
    assert one.ok("ack", token=first["token"])["acknowledged"]
    assert one.hears() == [rewrite, closed]
    assert one.hears() == []


def test_reusing_the_former_name_and_leaving_the_work_do_not_restore_old_reports(lab, note, one, two):
    note("plan.md", rule="notify")
    one.ok("set", instance="a", target="works.x", changes=["title=X", "status=active", "materials=[plan]"])
    two.register("plan.md", "revised plan\n")
    (lab.root / "a/plan.md").rename(lab.root / "b/plan.md")
    two.ok("register", instance="b", paths=["."])
    note("plan.md", "An unrelated note\n", rule="notify")
    two.register("plan.md", "An unrelated new edit\n")
    change(two, "status=done", "outcome=Ready")
    before = one.ok("changed", path="flowkit.yaml")
    assert [item["edition"] for item in before["reports"] if "id" in item] == [2]
    assert "+revised plan" in before["reports"][0]["diff"]
    assert one.ok("unfollow", instance="a")["changed"]
    one.ok("follow", instance="b")
    assert one.hears() == []


def test_a_handed_over_material_must_still_be_visible_from_its_work(lab, note, one, two, make_extension):
    lab.ok("install", source=str(make_extension("private-source", id="private")))
    lab.ok("connect", extension="private", folder="private")
    lab.write("a/instance.yaml", lab.read("a/instance.yaml") + "\nextensions: none\n")
    note("plan.md", rule="notify")
    one.ok("set", instance="a", target="works.x", changes=["title=X", "status=active", "materials=[plan]"])
    two.register("plan.md", "revised plan\n")
    (lab.root / "a/plan.md").rename(lab.root / "private/plan.md")
    two.ok("register", instance="private", paths=["."])
    assert "private/plan.md" not in one.watches()
    two.register("plan.md", "private edit\n", instance="private")
    assert all("id" not in item for item in one.hears())
    assert one.call("read", instance="a", ref="private:plan")["error"]["code"] == "not_visible"


def test_the_writer_can_acknowledge_a_report_after_two_handovers(lab, one, two):
    lab.ok("connect", extension="sample", folder="c")
    one.register("plan.md", "old plan\n")
    one.ok("describe", instance="a", note="plan", on_change="notify")
    two.register("plan.md", "revised plan\n")
    first = one.ok("changed", path="a/plan.md")
    [original] = first["reports"]

    (lab.root / "a/plan.md").rename(lab.root / "b/plan.md")
    assert two.ok("register", instance="b", paths=["."])["crossed"]
    (lab.root / "b/plan.md").rename(lab.root / "c/plan.md")
    assert two.ok("register", instance="c", paths=["."])["crossed"]

    assert one.ok("changed", path="c/plan.md")["reports"] == [original]
    assert one.ok("ack", token=first["token"])["acknowledged"]
    assert one.hears() == []


def test_a_failed_close_leaves_the_carrier_and_its_news(lab, carrying, two):
    two.register("far.md", "revised elsewhere\n", instance="b")
    two.ok("state", instance="a", target="works.x")
    result = two.call("set", instance="a", target="works.x", changes=["status=done"])
    assert result["error"]["code"] == "outcome_required"
    assert carrying.ok("follow")["bound"] == [{"instance": "a", "why": "work", "work": "works.x"}]
    [material] = carrying.hears()
    assert material["instance"] == "b" and material["id"] == "far"


def test_a_carrier_can_close_and_reopen_before_confirming_material_news(lab, carrying, two):
    two.register("plan.md", "seen before the end\n")
    assert [item["id"] for item in carrying.hears()] == ["plan"]
    two.register("far.md", "still to see\n", instance="b")
    change(carrying, "status=cancelled")
    carrying.ok("reopen", instance="a", target="works.x")
    change(carrying, "status=active")
    [report] = carrying.hears()
    assert report["instance"] == "b" and report["id"] == "far"
    assert carrying.hears() == []


def test_unfollow_discards_unconfirmed_news_of_a_work_that_ended(lab, carrying, two):
    two.register("far.md", "revised elsewhere\n", instance="b")
    change(two, "status=cancelled")
    assert len(carrying.ok("changed", path="flowkit.yaml")["reports"]) == 2
    assert carrying.ok("unfollow", instance="a")["changed"]
    carrying.ok("follow", instance="a")
    assert carrying.hears() == []


def test_opening_a_skill_for_a_work_makes_the_session_carry_it(lab, carrying, two):
    two.ok("open", address="a.do", work="other")
    assert two.ok("follow")["bound"] == [{"instance": "a", "why": "work", "work": "works.other"}]
    two.ok("open", address="a.do", work="x")
    assert len(two.ok("follow")["bound"]) == 2 and carrying.ok("follow")["bound"], "both carry it"


def test_opening_a_skill_for_a_paused_work_does_not_resume_it(lab, one, two):
    one.ok("set", instance="a", target="works.first", changes=["title=First"])
    one.ok("set", instance="a", target="works.x", changes=["title=X", "status=paused", "after=[first]"])
    assert two.ok("open", address="a.do", work="x")["text"]
    record = two.ok("state", instance="a", target="works.x")["state"]["works.x"]
    assert record["status"] == "paused" and record["skill"] == "do"
    assert two.ok("follow")["bound"] == []
    assert two.call("set", instance="a", target="works.x", changes=["status=active"])["error"]["code"] == "blocked"


# Waiting for an answer in a file.


def test_the_writer_of_a_file_with_a_rule_hears_of_the_answer(lab, one, two):
    ruled(lab, "questions", "notify")
    one.register("questions/bus.md", "Which bus?\n")
    one.register("plain.md", "one\n")
    assert one.ok("follow")["bound"] == [{"instance": "a", "why": "wrote", "note": "bus", "path": "questions/bus.md"}]
    lab.write("a/questions/bus.md", "Which bus?\nCAN\n")
    lab.write("a/plain.md", "two\n")
    assert two.hears("a/questions/bus.md") == []
    [answer] = one.hears("a/questions/bus.md")
    assert "+CAN" in answer["diff"] and one.text.endswith(GO_ON)


def test_a_rule_given_after_the_file_was_written_counts(lab, one, two):
    one.register("q.md", "?\n")
    before = one.signal()
    two.ok("describe", instance="a", note="q", on_change="notify")
    assert one.watches() == {"a/q.md"} and one.signal() != before, "a wrapper renews its list"
    two.ok("describe", instance="a", note="q", id="asked")
    lab.write("a/q.md", "!\n")
    assert [item["id"] for item in one.hears("a/q.md")] == ["asked"]


# Urgency, lost history and the end of a session.


def test_what_is_urgent_is_said_last(lab, note, one, two):
    note("alarm.md", rule={"hint": "Call back", "urgent": True})
    assert lab.yaml("a/map.yaml")["files"]["alarm.md"]["on_change"] == {"hint": "Call back", "urgent": True}
    one.ok("follow", instance="a")
    two.register("alarm.md", "two\n")
    [report] = one.hears()
    assert report["urgent"] is True and one.text.endswith("This is urgent, handle it now: `a:alarm`.")
    two.ok("set", instance="a", target="works.fire", changes=["title=Fire", "urgent=true"])
    two.ok("set", instance="a", target="works.tea", changes=["title=Tea"])
    assert len(one.hears()) == 2
    assert one.text.endswith("handle it now: `works.fire` of `a`. Tell the person about the rest in one line.")


@pytest.mark.parametrize("rule", [{"hint": "x", "urgent": "yes"}, {"urgent": True}, {"hint": "x", "operation": "react"},
                                  {"hint": "x", "soon": True}])
def test_rules_that_make_no_sense(lab, note, rule):
    note("n.md")
    lab.fails("describe", "invalid_value", instance="a", note="n", on_change=rule)


def test_lost_history_keeps_what_a_session_is_bound_to(lab, note, one, two):
    note("n.md", rule="notify")
    one.ok("follow", instance="a")
    one.ok("reset")
    two.register("n.md", "two\n")
    assert len(one.hears()) == 1


def test_a_session_that_is_gone_is_forgotten(lab, one, two, monkeypatch):
    one.ok("follow", instance="a")
    one.signal()
    now = time.time()
    monkeypatch.setattr("flowkit.kernel.hooks.changelog.time.time", lambda: now + 31 * 24 * 3600)
    two.ok("open")
    assert one.ok("follow")["bound"] == []


# The list of files a wrapper watches.


def test_the_watch_list_covers_what_the_session_is_bound_to(lab, note, one, two):
    note("n.md", rule="notify")
    note("plain.md")
    note("far.md", instance="b", rule="notify")
    ruled(lab, "inbox", "notify")
    one.ok("follow", instance="a")
    declared = {"flowkit.yaml", "a/instance.yaml", "a/map.yaml"}
    assert one.watches() == {"a/n.md", "a/inbox", "a/state/works.yaml", *declared}
    two.ok("set", instance="b", target="works.x", changes=["title=X", "status=active", "materials=[far, 'a:plain']"])
    assert two.watches() == {"b/state/works.yaml", "b/far.md", "a/plain.md"}


def test_news_and_new_bindings_change_the_signal(lab, note, one, two):
    note("n.md", rule="notify")
    signals = [one.signal()]
    one.ok("follow", instance="a")
    signals.append(one.signal())
    two.register("n.md", "two\n")
    signals.append(one.signal())
    one.register("n.md", "three\n")
    assert one.signal() != signals[2] and len({*signals}) == 3, "its own first text of a note is a new binding"
    signals.append(one.signal())
    one.register("n.md", "four\n")
    assert one.signal() == signals[3], "but its own changes are no news"


# Waiting on a host that cannot wake an agent.


def later(action, seconds=0.5):
    timer = threading.Timer(seconds, action)
    timer.start()
    return timer


@pytest.mark.parametrize("args", [{}, {"instance": "a"}])
@pytest.mark.parametrize("what", ["edit", "work", "arrival", "registered"])
def test_waiting_for_the_next_event(lab, note, one, two, args, what):
    note("n.md", rule="notify")
    ruled(lab, "inbox", "notify")
    lab.write("a/inbox/deep/.keep", "")
    one.ok("follow", instance="a")
    timer = later({"edit": lambda: lab.write("a/n.md", "two\n"),
                   "work": lambda: two.ok("set", instance="a", target="works.x", changes=["title=X"]),
                   "arrival": lambda: lab.write("a/inbox/deep/m.md", "mail\n"),
                   "registered": lambda: two.register("n.md", "two\n")}[what])
    started = time.monotonic()
    result = one.ok("wait", timeout=30, **args)
    timer.join()
    assert result["changed"] and not result["timed_out"] and time.monotonic() - started < 15
    [report] = result["reports"]
    assert report.get("work") == ("works.x" if what == "work" else None) and "token" in result


def test_waiting_in_one_instance_leaves_the_rest_for_later(lab, note, one, two):
    note("n.md", rule="notify")
    note("n.md", rule="notify", instance="b")
    for instance in ("a", "b"):
        one.ok("follow", instance=instance)
    two.register("n.md", "two\n", instance="b")
    result = one.ok("wait", instance="a", timeout=0.4)
    assert result["timed_out"] and result["reports"] == [] and "0.4 seconds" in result["text"]
    assert [item["instance"] for item in one.hears(command="wait", timeout=5)] == ["b"]
    assert one.call("wait", paths=["n.md"])["error"]["code"] == "invalid_request"


def test_an_event_waits_where_it_happened(lab, note, one, program):
    note("n.md", rule="notify")
    program.register("inbox/m.md", "mail\n")
    lab.write("a/n.md", "two\n")
    ruled(lab, "inbox", "notify")
    lab.write("a/inbox/new.md", "mail\n")
    text = one.ok("open", address="a")["text"]
    assert "1 changed" in text and "1 new" in text and "Changes with a rule" in text
    assert one.ok("follow")["bound"] == []
