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
