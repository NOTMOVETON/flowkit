"""Another instance whose map or works cannot be read: what goes on and says so, and what is refused."""

from __future__ import annotations

import pytest

MAP, WORKS, CLOSED = "c/map.yaml", "c/state/works.yaml", "c/archive/works.yaml"


@pytest.fixture
def three(project, make_extension, note):
    """Instances ``a``, ``b`` and ``c``. A note, a work and a closed work of ``c`` rely on ``a:x``."""
    project.ok("install", source=str(make_extension(state={"works": "core.works"})))
    for folder in ("a", "b", "c"):
        project.ok("connect", extension="sample", folder=folder)
    note(project, "a", "x.md", "First\n")
    note(project, "a", "free.md", "Nobody uses it\n")
    note(project, "c", "z.md")
    project.ok("link", instance="c", note="z", relation="about", targets=["a:x"])
    for name in ("live", "old"):
        project.ok("set", instance="c", target=f"works.{name}", changes=[f"title={name}", "materials+=a:x"])
    project.ok("set", instance="c", target="works.old", changes=["status=done", "outcome=Yes"])
    return project


def damage(workspace, path: str) -> str:
    """Make a file unreadable and return its text."""
    text = workspace.read(path)
    workspace.write(path, "format: 9\n")
    return text


def switch_off(workspace) -> str:
    """Break the instance ``c`` without damaging what it keeps, and return its good file."""
    text = workspace.read("c/instance.yaml")
    workspace.write("c/instance.yaml", text + "ruls: x\n")
    return text


def snapshot(workspace) -> dict:
    return {path: path.read_bytes() for path in workspace.root.rglob("*") if path.is_file()
            and ".flowkit" not in path.parts}


def code_of(path: str) -> str:
    return "invalid_map" if path == MAP else "invalid_state"


def names(result: dict, path: str | None = None) -> None:
    """Require that the answer names ``c`` with a reason, and the file when it is damaged."""
    [item] = result["not_checked"]
    assert item["instance"] == "c" and set(item) == {"instance", "problem"}
    assert item["problem"]["code"] == (code_of(path) if path else "invalid_fields")
    assert (path or "ruls") in item["problem"]["message"]


@pytest.mark.parametrize("path", [MAP, WORKS, CLOSED])
def test_a_note_is_not_handed_over_while_references_are_unknown(three, path):
    text = damage(three, path)
    (three.root / "a/x.md").rename(three.root / "b/x.md")
    before = snapshot(three)
    # A check waits and says why; other files of the instance are looked at as always.
    checked = three.ok("check", instance="b")
    assert checked["instances"][0]["new"] == ["x.md"] and "crossed" not in checked["instances"][0]
    names(checked, path)
    assert three.ok("check", instance="a")["instances"][0]["missing"] == [{"path": "x.md", "id": "x"}]
    three.ok("open", address="b")
    # Registering it would make another note of it.
    for given in ({}, {"moved_from": "a:x"}):
        error = three.fails("register", code_of(path), instance="b", paths=["x.md"], **given)
        assert path in error["message"]
        names(error["details"], path)
    assert snapshot(three) == before
    three.write("b/other.md", "Something else\n")
    before = snapshot(three)
    error = three.fails("register", code_of(path), instance="b", paths=["."])
    names(error["details"], path)
    assert snapshot(three) == before
    three.ok("register", instance="b", paths=["other.md"])
    three.write(path, text)
    done = three.ok("check", instance="b")
    assert done["instances"][0]["crossed"][0]["to"] == "b:x" and "not_checked" not in done
    assert "dangling_links" not in str(three.ok("problems")) and "dead_materials" not in str(three.ok("problems"))


@pytest.mark.parametrize("path", [MAP, WORKS, CLOSED])
def test_connect_and_disconnect_keep_the_notes_where_references_are_unknown(three, note, path):
    note(three, "a", "sub/y.md")
    three.ok("link", instance="c", note="z", relation="about", targets=["a:y"])
    text = damage(three, path)
    done = three.ok("connect", extension="sample", folder="a/sub")
    assert done["transfer_problem"]["code"] == code_of(path) and "transferred" not in done
    assert "y" in {entry["id"] for entry in three.yaml("a/map.yaml")["files"].values()}
    [claim] = three.ok("problems", instance="a")["instances"][0]["claimed_twice"]
    _, instance, file, _, former = claim["resolve"][0].split()
    three.fails("register", code_of(path), instance=instance, paths=[file], moved_from=former)
    three.write(path, text)
    three.ok("register", instance=instance, paths=[file], moved_from=former)
    assert three.yaml(MAP)["files"]["z.md"]["links"]["about"] == ["a:x", f"{instance}:y"]
    damage(three, path)
    three.fails("disconnect", code_of(path), address=instance, merge_into_parent=True)
    assert "a/sub" in three.addresses()


def test_a_handover_names_the_broken_instance_whose_works_it_cannot_correct(three, note):
    note(three, "a", "sub/y.md")
    good = switch_off(three)
    (three.root / "a/x.md").rename(three.root / "b/x.md")
    checked = three.ok("check", instance="b")
    assert checked["instances"][0]["crossed"][0]["from"] == "a:x"
    names(checked)
    connected = three.ok("connect", extension="sample", folder="a/sub")
    assert connected["transferred"]["notes"] == 1
    names(connected)
    merged = three.ok("disconnect", address=connected["address"], merge_into_parent=True)
    assert merged["transferred"]["notes"] == 1
    names(merged)
    (three.root / "b/x.md").rename(three.root / "a/x.md")
    names(three.ok("register", instance="a", paths=["x.md"], moved_from="b:x"))
    # What could be read was corrected.
    assert three.yaml(MAP)["files"]["z.md"]["links"] == {"about": ["a:x"]}
    three.write("c/instance.yaml", good)
    (three.root / "a/x.md").rename(three.root / "b/x.md")
    switch_off(three)
    assert "`c`" in three.ok("open", address="b")["text"]


@pytest.mark.parametrize("path", [MAP, WORKS, CLOSED])
def test_an_id_stays_while_references_to_it_may_be_hidden(three, path):
    damage(three, path)
    before = snapshot(three)
    for command, args in (("forget", {}), ("describe", {"id": "other"})):
        error = three.fails(command, code_of(path), instance="a", note="free", **args)
        assert path in error["message"]
        names(error["details"], path)
    three.fails("register", code_of(path), instance="a", paths=["free.md"], id="other")
    assert snapshot(three) == before
    three.ok("describe", instance="a", note="free", about="Still possible")
    done = three.ok("forget", instance="a", note="free", force=True)
    assert done["forgotten"] is True
    names(done, path)


def test_a_broken_instance_stops_no_change_but_is_named(three):
    switch_off(three)
    names(three.ok("describe", instance="a", note="free", id="other"))
    names(three.ok("forget", instance="a", note="other"))


def test_an_edition_stays_while_a_broken_instance_may_name_it(three, note):
    # Where the closed works of ``c`` lie says only its own file, which cannot be read below.
    three.write("c/instance.yaml", three.read("c/instance.yaml") + "places: {archive: kept}\n")
    note(three, "b", "y.md")
    three.ok("link", instance="b", note="y", relation="about", targets=["a:free@1"])
    three.ok("set", instance="c", target="works.live", changes=["materials=[a:free]"])
    three.ok("set", instance="c", target="works.live", changes=["status=done", "outcome=Yes"])
    good = switch_off(three)
    assert "deleted_editions" not in three.ok("unlink", instance="b", note="y", relation="about",
                                              targets=["a:free@1"])
    three.write("c/instance.yaml", good)
    assert three.ok("read", instance="c", ref="a:free@1")["archived"] is True


@pytest.mark.parametrize("path", [WORKS, CLOSED])
def test_problems_go_on_beside_damaged_works(three, path):
    three.ok("set", instance="b", target="works.mine", changes=["title=Mine", "materials+=a:x", "materials+=a:free"])
    three.ok("forget", instance="a", note="free", force=True)
    three.ok("forget", instance="a", note="x", force=True)
    damage(three, path)
    for found in (three.ok("problems", instance="b"), three.ok("problems")):
        [listed] = [item for item in found["instances"] if item["instance"] == "b"]
        assert [item["material"] for item in listed["dead_materials"]] == ["a:x", "a:free"]
        names(found, path)
    # The other file of works of the same instance still counts.
    [listed] = three.ok("problems", instance="c")["instances"]
    assert len(listed["dead_materials"]) == 1


def test_readers_name_a_damaged_map(three):
    damage(three, MAP)
    names(three.ok("links", instance="a", ref="x"), MAP)
    names(three.ok("problems", instance="a"), MAP)


@pytest.mark.parametrize("path", [MAP, WORKS])
def test_stale_references_are_no_silent_zero(three, note, path):
    three.ok("connect", extension="sample", folder="a/sub")
    note(three, "a.sub", "y.md")
    three.ok("link", instance="c", note="z", relation="about", targets=["a.sub:y"])
    text = damage(three, path)
    done = three.ok("disconnect", address="a")
    assert done["stale_references"] == {"a.sub": 1 if path == WORKS else 0}
    names(done, path)
    again = three.ok("connect", extension="sample", folder="a")
    names(again, path)
    three.ok("disconnect", address="a")
    error = three.fails("relink", code_of(path), old="a.sub", new="sub")
    names(error["details"], path)
    three.write(path, text)
    assert three.ok("relink", old="a.sub", new="sub")["references"] == 1
    assert "not_checked" not in three.ok("connect", extension="sample", folder="a")


@pytest.mark.parametrize("lost", [("c",), ("c", "d")])
def test_a_lost_folder_stops_no_change_in_the_others(three, note, lost):
    three.ok("connect", extension="core", folder="d")
    for folder in lost:
        (three.root / folder).rename(three.root / f"{folder}-moved")
    done = three.ok("describe", instance="a", note="free", id="spare")
    assert {item["instance"] for item in done["not_checked"]} == set(lost)
    three.ok("forget", instance="a", note="spare")
    note(three, "a", "y.md", "Goes to b\n")
    (three.root / "a/y.md").rename(three.root / "b/y.md")
    assert three.ok("register", instance="b", paths=["y.md"], moved_from="a:y")["crossed"]
    three.ok("disconnect", address="c")
    three.ok("connect", extension="sample", folder="c-moved")
    assert "a:x" in str(three.ok("links", instance="c-moved", ref="z"))


def test_the_damaged_file_is_named_and_not_another(three):
    switch_off(three)
    damage(three, MAP)
    error = three.fails("forget", "invalid_map", instance="a", note="free")
    assert MAP in error["message"] and "ruls" not in error["message"]


def test_a_new_note_names_a_map_that_may_know_it(three):
    (three.root / "c/z.md").rename(three.root / "b/z.md")
    damage(three, MAP)
    names(three.ok("register", instance="b", paths=["z.md"]), MAP)


def test_problems_does_not_repeat_the_broken_instance(three):
    switch_off(three)
    all_problems = three.ok("problems")
    assert [item["address"] for item in all_problems["broken"]] == ["c"]
    assert "not_checked" not in all_problems
    names(three.ok("problems", instance="a"))

    damage(three, MAP)
    all_problems = three.ok("problems")
    assert all_problems["broken"][0]["reason"]["code"] == "invalid_fields"
    names(all_problems, MAP)


def test_problems_keeps_a_damaged_archive_beside_a_merge_conflict(three):
    conflict = "<<<<<<< ours\nformat: 1\n=======\nformat: 2\n>>>>>>> theirs\n"
    three.write(MAP, conflict)
    assert three.ok("problems")["broken"][0]["reason"]["code"] == "unresolved_merge"
    assert "not_checked" not in three.ok("problems")

    three.write(CLOSED, conflict)
    [unread] = three.ok("problems")["not_checked"]
    assert unread["instance"] == "c"
    assert unread["problem"]["code"] == "invalid_state" and CLOSED in unread["problem"]["message"]


def test_relink_and_automatic_handover_go_on_beside_a_lost_folder(three, note):
    three.ok("connect", extension="sample", folder="a/sub")
    note(three, "a.sub", "nested.md", "Nested note\n")
    note(three, "b", "related.md")
    three.ok("link", instance="b", note="related", relation="about", targets=["a.sub:nested"])
    (three.root / "c").rename(three.root / "c-moved")
    (three.root / "a/x.md").rename(three.root / "b/x.md")

    checked = three.ok("check", instance="b")
    assert checked["instances"][0]["crossed"][0]["to"] == "b:x"
    assert checked["not_checked"][0]["problem"]["code"] == "missing_file"
    all_problems = three.ok("problems")
    assert [item["address"] for item in all_problems["broken"]] == ["c"]
    assert "not_checked" not in all_problems

    three.ok("disconnect", address="a")
    relinked = three.ok("relink", old="a.sub", new="sub")
    assert relinked["references"] == 1
    assert relinked["not_checked"][0]["problem"]["code"] == "missing_file"
    assert three.ok("links", instance="b", ref="related")["outgoing"][0]["note"] == "sub:nested"


def test_problems_does_not_repeat_an_archive_merge_conflict(three):
    three.write(CLOSED, "<<<<<<< ours\nformat: 1\n=======\nformat: 2\n>>>>>>> theirs\n")
    all_problems = three.ok("problems")
    assert all_problems["broken"][0]["reason"]["code"] == "unresolved_merge"
    assert "not_checked" not in all_problems


def test_relink_to_the_lost_folder_is_refused_before_rewriting(three, note):
    three.ok("connect", extension="sample", folder="b/sub")
    note(three, "b.sub", "nested.md")
    three.ok("link", instance="a", note="x", relation="about", targets=["b.sub:nested"])
    three.ok("disconnect", address="b")
    (three.root / "c").rename(three.root / "c-moved")
    before = snapshot(three)

    three.fails("relink", "broken_instance", old="b.sub", new="c")
    assert snapshot(three) == before
