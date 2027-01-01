"""Notices for notes that rely on a changed one, and the counts in ``status``."""

import pytest


@pytest.fixture
def linked(lab, note):
    """Two notes of ``b`` and one of ``a`` rely on ``a:n``."""
    note("n.md")
    note("near.md")
    note("far.md", instance="b")
    note("other.md", instance="b")
    lab.ok("link", instance="a", note="near", relation="based_on", targets=["n"])
    lab.ok("link", instance="b", note="far", relation="based_on", targets=["a:n"])
    lab.ok("link", instance="b", note="other", relation="based_on", targets=["a:n@1"])
    return lab


def edit(lab, text, command="register"):
    lab.write("a/n.md", text)
    lab.ok(command, instance="a", **{"paths" if command == "register" else "notes": ["n.md"]})


def test_every_instance_gets_one_notice_for_a_note(linked):
    assert linked.ok("notices", instance="b")["notices"] == []
    edit(linked, "two\n")
    edit(linked, "three\n", "accept")
    [notice] = linked.ok("notices", instance="b")["notices"]
    assert (notice["target"], notice["from"], notice["to"]) == ("a:n", 1, 3)
    assert notice["notes"] == [{"note": "far", "relation": "based_on"},
                               {"note": "other", "relation": "based_on", "pinned": 1}]
    assert notice["text"] == "`a:n` changed, edition 1 → 3; `far`, `other` rely on it"
    [own] = linked.ok("notices", instance="a")["notices"]
    assert own["target"] == "n" and own["text"].endswith("`near` relies on it")


def test_a_notice_that_cannot_be_shown_now_is_not_acknowledged(linked):
    linked.ok("link", instance="b", note="far", relation="based_on", targets=["other"])
    linked.write("b/other.md", "two\n")
    linked.ok("register", instance="b", paths=["other.md"])
    edit(linked, "two\n")
    linked.ok("disconnect", address="a")
    assert [item["target"] for item in linked.ok("notices", instance="b", ack=True)["notices"]] == ["other"]
    linked.ok("connect", extension="sample", folder="a")
    assert [item["target"] for item in linked.ok("notices", instance="b")["notices"]] == ["a:n"]


def test_entries_show_notices_until_they_are_acknowledged(linked):
    edit(linked, "two\n")
    assert linked.status()["counts"] == {"instances": 2, "broken": 0, "notices": 2}
    assert "`b` — 1" in linked.ok("open")["text"]
    text = linked.ok("open", address="b")["text"]
    assert "`a:n` changed, edition 1 → 2" in text and "`notices b --ack`" in text
    acknowledged = linked.ok("notices", instance="b", ack=True)
    assert len(acknowledged["notices"]) == 1 and acknowledged["acknowledged"] is True
    assert linked.ok("notices", instance="b")["notices"] == []
    assert linked.status()["counts"]["notices"] == 1
    edit(linked, "three\n")
    [notice] = linked.ok("notices", instance="b")["notices"]
    assert (notice["from"], notice["to"]) == (2, 3)


def test_a_watched_file_makes_notices_too(linked):
    linked.ok("describe", instance="a", note="n", on_change="notify")
    linked.write("a/n.md", "two\n")
    result = linked.ok("changed", path="a/n.md")
    assert "`b:far`" in result["text"] and "`near`" in result["text"]
    assert len(linked.ok("notices", instance="b")["notices"]) == 1


def test_an_unregistered_edit_or_a_description_makes_no_notice(linked):
    linked.ok("describe", instance="a", note="n", about="About")
    linked.write("a/n.md", "two\n")
    linked.ok("check")
    assert linked.status()["counts"]["notices"] == 0


def test_status_counts_broken_instances_and_creates_no_database(project, make_extension):
    project.ok("install", source=str(make_extension()))
    project.ok("connect", extension="sample", folder="a")
    before = {path for path in (project.root / ".flowkit").rglob("*.sqlite3")}
    project.ok("uninstall", extension="sample@1.0.0")
    assert project.status()["counts"] == {"instances": 0, "broken": 1, "notices": 0}
    assert {path for path in (project.root / ".flowkit").rglob("*.sqlite3")} == before


def test_notices_follow_a_note_that_was_handed_over(linked):
    edit(linked, "two\n")
    (linked.root / "a/n.md").rename(linked.root / "b/n.md")
    linked.ok("check", instance="b")
    [notice] = linked.ok("notices", instance="b")["notices"]
    assert notice["target"] == "n" and [item["note"] for item in notice["notes"]] == ["far", "other"]
    [own] = linked.ok("notices", instance="a")["notices"]
    assert own["target"] == "b:n" and own["text"].startswith("`b:n` changed")


def test_notices_follow_the_notes_that_rely_on_the_changed_one(linked):
    edit(linked, "two\n")
    # The id is taken in the other instance, so the note gets another one there.
    linked.write("b/near.md", "of b\n")
    linked.ok("register", instance="b", paths=["near.md"])
    (linked.root / "b/sub").mkdir()
    (linked.root / "a/near.md").rename(linked.root / "b/sub/near.md")
    [moved] = linked.ok("check", instance="b")["instances"][0]["crossed"]
    [notice] = linked.ok("notices", instance="b")["notices"]
    assert [item["note"] for item in notice["notes"]] == ["far", "other", moved["to"].partition(":")[2]]
    assert (notice["from"], notice["to"]) == (1, 2)
    assert linked.ok("notices", instance="a")["notices"] == []


def test_notices_follow_a_renamed_note_and_a_relinked_instance(linked):
    linked.ok("unlink", instance="b", note="other", relation="based_on", targets=["a:n@1"])
    edit(linked, "two\n")
    linked.ok("describe", instance="b", note="far", id="distant")
    assert [item["note"] for item in linked.ok("notices", instance="b")["notices"][0]["notes"]] == ["distant"]
    (linked.root / "a").rename(linked.root / "c")
    linked.write("flowkit.yaml", linked.read("flowkit.yaml").replace("- a\n", "- c\n"))
    assert linked.ok("notices", instance="b")["notices"] == []
    linked.ok("relink", old="a", new="c")
    [notice] = linked.ok("notices", instance="b")["notices"]
    assert notice["target"] == "c:n" and notice["to"] == 2
    assert [item["target"] for item in linked.ok("notices", instance="c")["notices"]] == ["n"]


def test_the_entry_says_which_notes_to_check(lab, linked, note):
    note("n.md", "Another text")
    text = lab.ok("open", address="b")["text"]
    section = text[text.index("## Notices"):]
    assert "Check whether the notes that rely on them are still right, then run `notices b --ack`." in section
    assert "`a:n` changed, edition 1 → 2" in section and "rely on it" in section
