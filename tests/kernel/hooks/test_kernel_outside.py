"""Edits of the owner wait for a decision; the session's own do not."""

from __future__ import annotations

import sqlite3
import subprocess
import time

import pytest

from flowkit.kernel import api


def run(lab, session, command, **args):
    return api.dispatch(command, args, session=session, root=lab.root)


def register(lab, session, *paths, **args):
    return run(lab, session, "register", instance="a", paths=list(paths), **args)


@pytest.mark.parametrize("entry", [("open", {"address": "a"}), ("check", {"instance": "a"})])
def test_what_the_first_check_finds_needs_the_owner(lab, note, entry):
    note("n.md", "one\n")
    lab.write("a/n.md", "owner\n")
    command, args = entry
    first = run(lab, "s2", command, **args)
    if command == "open":
        assert "1 changed outside this session" in first["text"]
    else:
        assert first["instances"][0]["changed"] == [{"path": "n.md", "id": "n", "outside": True}]
    lab.write("a/n.md", "owner and agent\n")
    refused = register(lab, "s2", "n.md")["error"]
    assert refused["code"] == "changed_outside" and refused["details"]["count"] == 1
    assert "accept a n" in refused["message"] and "revert a n" in refused["message"]
    [found] = refused["details"]["notes"]
    assert (found["added"], found["removed"]) == (1, 1) and "+owner and agent" in found["diff"]
    assert lab.yaml("a/map.yaml")["files"]["n.md"]["edition"] == 1
    assert run(lab, "s2", "accept", instance="a", notes=["n"])["notes"][0]["edition"] == 2
    lab.write("a/n.md", "agent\n")
    assert register(lab, "s2", "n.md")["notes"][0]["edition"] == 3


def test_revert_clears_the_mark(lab, note):
    note("n.md", "one\n")
    lab.write("a/n.md", "owner\n")
    for session in ("s2", "s3"):
        run(lab, session, "check", instance="a")
    assert run(lab, "s2", "revert", instance="a", notes=["n"])["ok"]
    lab.write("a/n.md", "agent\n")
    assert register(lab, "s3", "n.md")["ok"]


def test_later_edits_are_the_sessions_own(lab, note):
    note("n.md", "one\n")
    run(lab, "s2", "check", instance="a")
    lab.write("a/n.md", "agent\n")
    assert run(lab, "s2", "check", instance="a")["instances"][0]["changed"] == [{"path": "n.md", "id": "n"}]
    assert register(lab, "s2", "n.md")["ok"]
    # Who registers first and checks later knows the note too.
    lab.write("a/m.md", "one\n")
    assert register(lab, "s4", "m.md")["ok"]
    lab.write("a/m.md", "two\n")
    run(lab, "s4", "check", instance="a")
    assert register(lab, "s4", "m.md")["ok"]


def test_an_edit_found_right_before_another_one_needs_the_owner(lab, note):
    note("n.md", "one\n")
    path = str(lab.root / "a/n.md")
    run(lab, "s2", "check", instance="a")
    assert "outside" not in run(lab, "s2", "note-status", path=path, before_edit=True)
    lab.write("a/n.md", "owner\n")
    assert "outside" not in run(lab, "s2", "note-status", path=path)
    assert [run(lab, "s2", "note-status", path=path, before_edit=True)["outside"]["first"] for _ in range(2)] == [
        True, False]
    assert register(lab, "s2", "n.md")["error"]["code"] == "changed_outside"
    assert run(lab, "s3", "accept", instance="a", notes=["n"])["ok"]
    lab.write("a/n.md", "agent\n")
    assert register(lab, "s2", "n.md")["ok"], "Another text was registered since, so the mark is void"


def test_a_file_with_a_rule_expects_its_owner(lab, note):
    note("n.md", "one\n", rule="notify")
    lab.write("a/n.md", "owner\n")
    assert "outside" not in run(lab, "s2", "check", instance="a")["instances"][0]["changed"][0]
    assert "outside" not in run(lab, "s2", "note-status", path=str(lab.root / "a/n.md"), before_edit=True)
    assert register(lab, "s2", "n.md")["ok"]


def status(lab, path):
    found = run(lab, "s", "note-status", path=path)
    return found["instance"], found["status"], found["candidate"]


def test_which_files_are_candidates(lab, note):
    lab.write(".gitignore", "node_modules/\n*.log\n.flowkit/\n")
    subprocess.run(["git", "init", "-q", str(lab.root)], check=True)
    note("deep/n.md")
    for path in ("x.md", "x.log", "node_modules/p/readme.md", "deep/y.md", "src/code.py", "src/more/code.py"):
        lab.write(f"a/{path}", "x\n")
    [found] = lab.ok("check", instance="a")["instances"]
    assert found["new"] == ["deep/y.md", "x.md"] and found["other_unregistered"] == 2
    assert status(lab, "a/x.md") == ("a", "new", True) and status(lab, "a/deep/n.md") == ("a", "unchanged", True)
    assert status(lab, "a/src/code.py") == ("a", "new", False) and status(lab, "a/x.log") == ("a", "new", False)
    assert status(lab, "a/map.yaml") == status(lab, "loose.md") == (None, "none", False)
    lab.fails("register", "ignored_path", instance="a", paths=["node_modules/p/readme.md"])
    lab.ok("register", instance="a", paths=["src/code.py"])
    lab.ok("register", instance="a", paths=["x.log"], force=True)
    lab.ok("describe", instance="a", note="src", about="Code notes")
    assert status(lab, "a/src/more/code.py") == ("a", "new", True)
    [found] = lab.ok("problems", instance="a")["instances"]
    assert found["unregistered"] == ["deep/y.md", "src/more/code.py", "x.md"] and "other_unregistered" not in found


def test_notes_that_git_ignores_on_purpose_stay_notes(lab, note):
    lab.write(".gitignore", "/a/\n/b/private/\n")
    subprocess.run(["git", "init", "-q", str(lab.root)], check=True)
    lab.write("a/n.md", "x\n")
    assert lab.ok("check", instance="a")["instances"][0]["new"] == ["n.md"]
    lab.write("b/private/n.md", "x\n")
    assert "new" not in lab.ok("check", instance="b")["instances"][0]
    lab.ok("describe", instance="b", note="private", about="Private notes")
    assert lab.ok("check", instance="b")["instances"][0]["new"] == ["private/n.md"]


@pytest.fixture
def edited_outside(lab, note):
    """The owner edited ``a:n``, session s2 has seen that, moved the file and went on editing."""
    note("n.md", "one\n")
    lab.write("a/n.md", "owner\n")
    run(lab, "s2", "check", instance="a")
    return lab


def move(lab, place):
    (lab.root / "a/n.md").rename(lab.root / place)
    lab.write(place, "owner and agent\n")


@pytest.mark.parametrize("given", [{"moved_from": "n.md"}, {"id": "n"}])
def test_the_mark_follows_a_file_that_moved(edited_outside, given):
    lab = edited_outside
    move(lab, "a/m.md")
    run(lab, "s2", "check", instance="a")  # Says that the file is missing, which settles nothing.
    refused = register(lab, "s2", "m.md", **given)["error"]
    assert refused["code"] == "changed_outside" and "accept a m.md --moved-from n.md" in refused["message"]
    [found] = refused["details"]["notes"]
    assert found["path"] == "m.md" and "+owner and agent" in found["diff"]
    assert list(lab.yaml("a/map.yaml")["files"]) == ["n.md"]
    [done] = run(lab, "s2", "accept", instance="a", notes=["m.md"], moved_from="n.md")["notes"]
    assert (done["path"], done["id"], done["edition"]) == ("m.md", "n", 2)
    lab.write("a/m.md", "agent\n")
    assert register(lab, "s2", "m.md")["ok"]


def test_the_mark_follows_a_file_to_another_instance(edited_outside):
    lab = edited_outside
    move(lab, "b/n.md")
    args = {"instance": "b", "paths": ["n.md"], "moved_from": "a:n"}
    refused = run(lab, "s2", "register", **args)["error"]
    assert refused["code"] == "changed_outside" and "accept b n.md --moved-from a:n" in refused["message"]
    assert "n.md" in lab.yaml("a/map.yaml")["files"], "Nothing is handed over before the owner has decided"
    done = run(lab, "s2", "accept", instance="b", notes=["n.md"], moved_from="a:n")
    assert done["crossed"][0]["to"] == "b:n" and done["notes"][0]["edition"] == 2


def test_the_mark_of_a_note_that_was_handed_over_stays(edited_outside):
    lab = edited_outside
    (lab.root / "a/n.md").rename(lab.root / "b/n.md")
    # Another session, which did not see the edit of the owner, hands the note over and does not register the edit.
    lab.write("b/n.md", "one\n")
    assert run(lab, "s3", "check", instance="b")["instances"][0]["crossed"]
    lab.write("b/n.md", "owner\n")
    assert register(lab, "s2", "n.md")["error"]["code"] == "missing_file"
    assert run(lab, "s2", "register", instance="b", paths=["n.md"])["error"]["code"] == "changed_outside"


def test_a_file_that_was_no_note_cannot_be_accepted(lab, note):
    lab.write("a/m.md", "x\n")
    assert run(lab, "s2", "accept", instance="a", notes=["m.md"], moved_from="n.md")["error"]["code"] == "unknown_note"


def test_moving_an_unmarked_note_needs_nobody(lab, note):
    note("n.md", "one\n")
    run(lab, "s2", "check", instance="a")
    move(lab, "a/m.md")
    assert register(lab, "s2", "m.md", moved_from="n.md")["notes"][0]["edition"] == 2


@pytest.mark.parametrize("paths", [["n.md"], ["."]])
def test_whoever_never_looked_is_asked_about_an_edit(lab, note, paths):
    note("n.md", "one\n")
    note("ruled.md", "one\n", rule="notify")
    lab.write("a/n.md", "owner\n")
    lab.write("a/ruled.md", "owner\n")
    result = register(lab, "s2", *paths)
    refused = result["error"]["message"] if paths == ["n.md"] else result["changed_outside"]["message"]
    assert "accept a n" in refused and lab.yaml("a/map.yaml")["files"]["n.md"]["edition"] == 1
    assert run(lab, "s2", "accept", instance="a", notes=["n"])["ok"]
    lab.write("a/n.md", "agent\n")
    assert register(lab, "s2", "n.md", "ruled.md")["ok"]


@pytest.mark.parametrize("target", ["a", "b"])
def test_whoever_never_looked_is_asked_about_a_moved_note(lab, note, target):
    note("n.md", "one\n")
    (lab.root / "a/n.md").rename(lab.root / f"{target}/m.md")
    lab.write(f"{target}/m.md", "owner\n")
    given = {"instance": target, "moved_from": "n.md" if target == "a" else "a:n"}
    assert run(lab, "s2", "register", paths=["m.md"], **given)["error"]["code"] == "changed_outside"
    assert run(lab, "s2", "accept", notes=["m.md"], **given)["ok"]


def test_an_executor_is_not_asked_about_its_own_edit(lab, note):
    note("n.md", "one\n")
    note("m.md", "one\n")
    lab.write("a/m.md", "owner\n")
    made = run(lab, "s1", "assignments.create", address="a.do", inputs={"task": "Look"}, request_id="r",
               delegate=True)
    assert made["ok"], made
    assert run(lab, "s2", "open", assignment=made["id"])["ok"]
    lab.write("a/n.md", "executor\n")
    assert register(lab, "s2", "n.md")["ok"]
    assert register(lab, "s2", "m.md")["error"]["code"] == "changed_outside"


def test_being_asked_about_one_note_is_no_check_of_the_others(lab, note):
    note("n.md", "one\n")
    note("m.md", "one\n")
    for name in ("n", "m"):
        lab.write(f"a/{name}.md", "owner\n")
    assert register(lab, "s2", "n.md")["error"]["code"] == "changed_outside"
    assert register(lab, "s2", "m.md")["error"]["code"] == "changed_outside"
    found = run(lab, "s2", "check", instance="a")["instances"][0]["changed"]
    assert [item["outside"] for item in found] == [True, True]


@pytest.mark.parametrize("look", [False, True])
def test_who_saw_the_registered_text_before_its_edit_is_not_asked(lab, note, look):
    note("n.md", "one\n")
    path = str(lab.root / "a/n.md")
    assert "outside" not in run(lab, "s2", "note-status", path=path, before_edit=True)
    lab.write("a/n.md", "agent\n")
    if look:
        assert "outside" not in run(lab, "s2", "check", instance="a")["instances"][0]["changed"][0]
    assert register(lab, "s2", "n.md")["notes"][0]["edition"] == 2
    lab.write("a/n.md", "owner\n")
    assert run(lab, "s2", "note-status", path=path, before_edit=True)["outside"]["first"]
    assert register(lab, "s2", "n.md")["error"]["code"] == "changed_outside"


@pytest.mark.parametrize("unchanged_registration", [False, True])
def test_preparing_to_edit_expires_even_if_a_no_op_was_registered(lab, note, monkeypatch, unchanged_registration):
    note("n.md", "one\n")
    now = time.time()
    monkeypatch.setattr("flowkit.kernel.sessions.outside.time.time", lambda: now)
    run(lab, "s2", "note-status", path="a/n.md", before_edit=True)
    if unchanged_registration:
        assert register(lab, "s2", "n.md")["notes"][0]["status"] == "unchanged"
    now += 121
    lab.write("a/n.md", "owner\n")
    refused = register(lab, "s2", "n.md")["error"]
    assert refused["code"] == "changed_outside" and "accept a n" in refused["message"]
    assert lab.yaml("a/map.yaml")["files"]["n.md"]["edition"] == 1


def test_preparing_to_edit_expires_when_somebody_registers_another_edition(lab, note):
    note("n.md", "one\n")
    run(lab, "s2", "note-status", path="a/n.md", before_edit=True)
    lab.write("a/n.md", "another edition\n")
    assert run(lab, "s3", "accept", instance="a", notes=["n"])["ok"]
    lab.write("a/n.md", "owner\n")
    assert register(lab, "s2", "n.md")["error"]["code"] == "changed_outside"


@pytest.mark.parametrize("stale", [False, True])
def test_registration_of_a_moved_edit_uses_the_preparation_of_its_source(lab, note, monkeypatch, stale):
    note("n.md", "one\n")
    now = time.time()
    monkeypatch.setattr("flowkit.kernel.sessions.outside.time.time", lambda: now)
    run(lab, "s2", "note-status", path="a/n.md", before_edit=True)
    if stale:
        now += 121
    move(lab, "b/n.md")
    result = run(lab, "s2", "register", instance="b", paths=["n.md"], moved_from="a:n")
    if stale:
        assert result["error"]["code"] == "changed_outside"
        assert "n.md" in lab.yaml("a/map.yaml")["files"]
    else:
        assert result["ok"] and result["notes"][0]["edition"] == 2


def test_migration_keeps_outside_marks_but_drops_old_ambiguous_preparations(lab, note):
    note("n.md", "one\n")
    note("m.md", "one\n")
    run(lab, "s2", "note-status", path="a/n.md", before_edit=True)
    lab.write("a/m.md", "owner\n")
    run(lab, "s3", "note-status", path="a/m.md", before_edit=True)
    with sqlite3.connect(lab.root / ".flowkit/store.sqlite3") as database:
        database.executescript("""
            CREATE TABLE old_outside_edits (
                session TEXT NOT NULL, instance TEXT NOT NULL, note TEXT NOT NULL, digest TEXT,
                told INTEGER NOT NULL DEFAULT 0, at REAL NOT NULL,
                PRIMARY KEY(session, instance, note)) WITHOUT ROWID;
            INSERT INTO old_outside_edits SELECT session, instance, note, digest, told, at FROM outside_edits;
            DROP TABLE outside_edits;
            ALTER TABLE old_outside_edits RENAME TO outside_edits;
            UPDATE areas SET version = 1 WHERE name = 'outside';
        """)
    lab.write("a/n.md", "owner\n")
    assert register(lab, "s2", "n.md")["error"]["code"] == "changed_outside"
    assert not run(lab, "s3", "note-status", path="a/m.md", before_edit=True)["outside"]["first"]


def test_a_read_does_not_count_as_the_sessions_first_check(lab, note):
    note("n.md", "one\n")
    assert run(lab, "s2", "read", instance="a", ref="n")["status"] == "unchanged"
    lab.write("a/n.md", "owner\n")
    assert run(lab, "s2", "check", instance="a")["instances"][0]["changed"][0]["outside"]


def test_nobody_is_asked_about_new_files_or_without_a_key(lab, note):
    note("n.md", "one\n")
    lab.write("a/new.md", "agent\n")
    assert register(lab, "s2", "new.md")["ok"]
    lab.write("a/n.md", "somebody\n")
    assert register(lab, None, "n.md")["notes"][0]["edition"] == 2


def test_an_old_mark_of_another_text_does_not_hide_a_new_edit(lab, note):
    note("n.md", "one\n")
    path = str(lab.root / "a/n.md")
    lab.write("a/n.md", "owner\n")
    assert run(lab, "s2", "note-status", path=path, before_edit=True)["outside"]
    lab.ok("accept", instance="a", notes=["n"])
    lab.write("a/n.md", "owner again\n")
    assert run(lab, "s2", "check", instance="a")["instances"][0]["changed"][0]["outside"]


def test_what_a_session_did_is_remembered_as_long_as_it_is_there(lab, note, monkeypatch):
    note("n.md", "one\n")
    note("m.md", "one\n")
    now, day = [time.time()], 24 * 3600
    monkeypatch.setattr("flowkit.kernel.sessions.outside.time.time", lambda: now[0])
    lab.write("a/m.md", "owner\n")
    run(lab, "s2", "check", instance="a")
    for key in ("s3", "s4"):  # The first check of another session clears away what is old.
        now[0] += 20 * day
        run(lab, "s2", "check", instance="a")
        run(lab, key, "check", instance="a")
    lab.write("a/n.md", "agent\n")
    found = {item["id"]: "outside" in item for item in run(lab, "s2", "check", instance="a")["instances"][0]["changed"]}
    assert found == {"n": False, "m": True}
    now[0] += 31 * day
    run(lab, "s5", "check", instance="a")
    assert run(lab, "s2", "check", instance="a")["instances"][0]["changed"][1]["outside"]
