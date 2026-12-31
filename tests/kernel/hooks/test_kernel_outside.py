"""Edits of the owner wait for a decision; the session's own do not."""

from __future__ import annotations

import subprocess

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
    assert register(lab, "s3", "n.md")["ok"]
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
