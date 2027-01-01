"""Notes that get another instance: a folder that becomes one, a file that crosses a border."""

from __future__ import annotations

import json

import pytest

from flowkit.kernel.storage import register


def files(workspace, folder: str) -> dict:
    return workspace.yaml(f"{folder}/map.yaml")["files"]


def problems(workspace, instance: str) -> dict:
    found = workspace.ok("problems", instance=instance)["instances"]
    return found[0] if found else {}


@pytest.fixture
def nested(one, note):
    """Instance ``a`` with notes in ``a/sub``: pinned, linked, with a rule and with materials in works."""
    note(one, "a", "sub/x.md", "First\n")
    note(one, "a", "sub/y.md")
    note(one, "a", "top.md")
    one.ok("describe", instance="a", note="sub", about="Inner notes")
    note(one, "a", "sub/deep/z.md")
    one.ok("describe", instance="a", note="sub/deep", about="Deep")
    one.ok("describe", instance="a", note="y", on_change="notify")
    one.ok("link", instance="a", note="top", relation="about", targets=["x@1", "y"])
    one.ok("link", instance="a", note="y", relation="about", targets=["x", "top"])
    note(one, "a", "sub/x.md", "Second\n")
    return one


def test_a_folder_that_becomes_an_instance_takes_its_notes_along(nested):
    before = files(nested, "a")
    done = nested.ok("connect", extension="sample", folder="a/sub")
    inner = done["address"]
    assert done["transferred"] == {"from": "a", "notes": 3, "references": 3}
    outer, taken = files(nested, "a"), files(nested, "a/sub")
    assert set(outer) == {"top.md"} and set(taken) == {"x.md", "y.md", "deep/z.md"}
    assert "sub/deep" not in nested.yaml("a/map.yaml")["folders"]
    assert nested.yaml("a/sub/map.yaml")["folders"]["deep"] == {"about": "Deep"}
    for name in ("x.md", "y.md"):
        assert {key: value for key, value in taken[name].items() if key != "links"} == {
            key: value for key, value in before[f"sub/{name}"].items() if key != "links"}
    assert outer["top.md"]["links"]["about"] == [f"{inner}:x@1", f"{inner}:y"]
    assert taken["y.md"]["links"]["about"] == ["x", "a:top"]
    old = nested.ok("read", instance="a", ref=f"{inner}:x@1")
    assert old["archived"] is True and old["file"] == str(nested.root / "a/sub/archive/editions/x/1.md")
    assert not (nested.root / "a/archive/editions/x").exists()
    nested.write("a/sub/x.md", "Broken\n")
    nested.ok("revert", instance=inner, notes=["x"])
    assert nested.read("a/sub/x.md") == "Second\n"
    for address in ("a", inner):
        assert not {"dangling_links", "claimed_twice", "unregistered", "missing"} & set(problems(nested, address))


def test_disconnecting_gives_the_notes_back_only_when_asked(nested):
    before = files(nested, "a")
    inner = nested.ok("connect", extension="sample", folder="a/sub")["address"]
    left = nested.ok("disconnect", address=inner)
    assert left["notes_left"]["count"] == 3 and left["notes_left"]["now_unregistered_in"] == "a"
    assert set(files(nested, "a")) == {"top.md"}
    assert nested.ok("connect", extension="sample", folder="a/sub")["address"] == inner
    done = nested.ok("disconnect", address=inner, merge_into_parent=True)
    assert done["transferred"]["to"] == "a" and done["transferred"]["notes"] == 3
    assert files(nested, "a") == before
    assert nested.ok("read", instance="a", ref="x@1")["archived"] is True
    assert "dangling_links" not in problems(nested, "a")


def test_only_a_nested_instance_can_be_merged(one):
    one.fails("disconnect", "invalid_request", address="a", merge_into_parent=True)
    assert list(one.addresses()) == ["a"]


def test_an_id_that_is_taken_gets_a_number(two, note):
    note(two, "a", "x.md", "From a\n")
    note(two, "a", "y.md")
    note(two, "b", "other/x.md", "Of b\n")
    two.ok("link", instance="a", note="y", relation="about", targets=["x"])
    (two.root / "a/x.md").rename(two.root / "b/x.md")
    assert two.ok("check", instance="a")["instances"][0]["crossed"] == [
        {"from": "a:x", "to": "b:x-2", "path": "b/x.md"}]
    assert files(two, "a")["y.md"]["links"] == {"about": ["b:x-2"]}


@pytest.mark.parametrize("by", ["check", "register", "open"])
def test_an_unchanged_file_is_followed_across_the_border(two, note, by):
    note(two, "a", "x.md", "First\n", about="Mine")
    note(two, "b", "z.md")
    two.ok("link", instance="b", note="z", relation="about", targets=["a:x@1"])
    note(two, "a", "x.md", "Second\n")
    (two.root / "b/in").mkdir()
    (two.root / "a/x.md").rename(two.root / "b/in/x.md")
    if by == "check":
        assert two.ok("check", instance="b")["instances"][0]["crossed"][0]["to"] == "b:x"
    elif by == "register":
        assert two.ok("register", instance="b", paths=["in/x.md"])["crossed"][0]["from"] == "a:x"
    else:
        two.ok("open", address="b")
    entry = files(two, "b")["in/x.md"]
    assert (entry["id"], entry["edition"], entry["about"]) == ("x", 2, "Mine") and files(two, "a") == {}
    assert files(two, "b")["z.md"]["links"] == {"about": ["x@1"]}
    assert two.ok("read", instance="b", ref="x@1")["archived"] is True


def test_equal_files_are_not_guessed(two, note):
    note(two, "a", "x.md", "Same\n")
    (two.root / "a/x.md").unlink()
    two.write("b/one.md", "Same\n")
    two.write("b/two.md", "Same\n")
    [found] = two.ok("check", instance="b")["instances"]
    assert not found.get("crossed") and set(found["new"]) == {"one.md", "two.md"}
    assert set(files(two, "a")) == {"x.md"}


def test_a_moved_and_edited_file_is_named(two, note):
    note(two, "a", "x.md", "First\n")
    note(two, "a", "y.md")
    two.ok("link", instance="a", note="y", relation="about", targets=["x"])
    two.write("b/n.md", "Edited\n")
    two.fails("register", "invalid_request", instance="b", paths=["n.md"], moved_from="a:x")
    (two.root / "a/x.md").unlink()
    done = two.ok("register", instance="b", paths=["n.md"], moved_from="a:x")
    assert done["crossed"] == [{"from": "a:x", "to": "b:x", "path": "b/n.md"}]
    assert done["notes"][0]["edition"] == 2 and files(two, "a")["y.md"]["links"] == {"about": ["b:x"]}


def test_materials_follow_a_note(project, make_extension, note):
    project.ok("install", source=str(make_extension(state={"works": "core.works"})))
    project.ok("connect", extension="sample", folder="a")
    note(project, "a", "sub/x.md", "First\n")
    for name, changes in (("live", []), ("closed", ["status=done", "outcome=Yes"])):
        project.ok("set", instance="a", target=f"works.{name}", changes=[f"title={name}", "materials+=x", *changes])
    inner = project.ok("connect", extension="sample", folder="a/sub")["address"]
    assert project.yaml("a/state/works.yaml")["works"]["live"]["materials"] == [f"{inner}:x"]
    assert project.yaml("a/archive/works.yaml")["works"]["closed"]["materials"] == [f"{inner}:x@1"]
    assert "dead_materials" not in problems(project, "a")


def test_a_file_claimed_by_two_maps_is_reported(one, note):
    note(one, "a", "sub/x.md")
    entry = files(one, "a")["sub/x.md"]
    inner = one.ok("connect", extension="sample", folder="a/sub")["address"]
    outer = one.yaml("a/map.yaml")
    outer["files"] = {"sub/x.md": entry}
    one.write("a/map.yaml", json.dumps(outer))
    for address in ("a", inner):
        [claim] = problems(one, address)["claimed_twice"]
        assert claim["path"] == "a/sub/x.md" and claim["belongs_to"] == inner
        assert claim["claimed_by"] == ["a:x", f"{inner}:x"]
        assert one.ok("check", instance=address)["instances"][0]["claimed_twice"] == [claim]
    _, instance, path, _, former = claim["resolve"][0].split()
    one.ok("register", instance=instance, paths=[path], moved_from=former)
    assert files(one, "a") == {} and "claimed_twice" not in problems(one, inner)


def test_a_type_the_new_instance_does_not_know_stays_readable(two, note):
    note(two, "a", "x.md", "First\n", type="report")
    (two.root / "a/x.md").rename(two.root / "b/x.md")
    two.ok("check", instance="b")
    assert files(two, "b")["x.md"]["type"] == "report"
    two.write("b/x.md", "Second\n")
    assert two.ok("register", instance="b", paths=["x.md"])["notes"][0]["edition"] == 2
    two.ok("problems", instance="b")
    two.ok("open", address="b")


@pytest.fixture
def leaving(two, note):
    """A pinned and linked note ``a:x`` whose edited file lies in ``b`` now, and an unchanged one, ``a:same``."""
    note(two, "a", "x.md", "First\n")
    note(two, "a", "same.md", "Same\n")
    note(two, "a", "y.md")
    note(two, "b", "taken.md")
    two.ok("link", instance="a", note="y", relation="about", targets=["x@1", "same"])
    (two.root / "a/x.md").unlink()
    two.write("b/x.md", "Edited\n")
    (two.root / "a/same.md").rename(two.root / "b/same.md")
    two.write("b/log.txt", "ignored\n")
    two.ok("ignore", instance="b", add=["*.txt"])
    return two


@pytest.mark.parametrize("command, code, args", [
    ("register", "missing_file", {"paths": ["none.md"], "moved_from": "a:x"}),
    ("register", "unknown_type", {"paths": ["x.md"], "moved_from": "a:x", "type": "gone"}),
    ("register", "invalid_name", {"paths": ["x.md"], "moved_from": "a:x", "id": "not an id"}),
    ("register", "id_taken", {"paths": ["x.md"], "moved_from": "a:x", "id": "taken"}),
    ("register", "id_in_use", {"paths": ["x.md"], "moved_from": "a:x", "id": "fresh"}),
    ("register", "invalid_value", {"paths": ["x.md"], "moved_from": "a:x", "about": "two\nlines"}),
    ("register", "unknown_type", {"paths": ["same.md"], "type": "gone"}),
    ("register", "missing_file", {"paths": ["same.md", "none.md"]}),
    ("register", "ignored_path", {"paths": ["same.md", "log.txt"]}),
    ("register", "unknown_type", {"paths": ["."], "type": "gone"}),
    ("accept", "missing_file", {"notes": ["none.md"], "moved_from": "a:x"}),
])
def test_a_refused_registration_hands_nothing_over(leaving, command, code, args):
    def everything():
        return {path: path.read_bytes() for path in leaving.root.rglob("*") if path.is_file()
                and not {"digests.json", "maps.json"} & {path.name} and "store" not in path.name}

    before = everything()
    leaving.fails(command, code, instance="b", **args)
    assert everything() == before
    crossed = leaving.ok("register", instance="b", paths=["x.md"], moved_from="a:x", type="claim")["crossed"]
    assert crossed == [{"from": "a:x", "to": "b:x", "path": "b/x.md"}]
    assert leaving.ok("read", instance="a", ref="b:x@1")["archived"] is True


def test_a_folder_skips_a_move_whose_edition_cannot_be_read(two, note):
    note(two, "a", "bad.md", "Trouble")
    note(two, "a", "good.md", "Ready")
    note(two, "a", "source.md")
    two.ok("link", instance="a", note="source", relation="about", targets=["bad@1", "good"])
    edition = two.root / "a/archive/editions/bad/1.md"
    edition.unlink()
    edition.mkdir()
    (two.root / "b/wiki").mkdir()
    for name in ("bad.md", "good.md"):
        (two.root / "a" / name).rename(two.root / "b/wiki" / name)
    two.write("b/wiki/new.md", "New text")

    error = two.fails("register", "invalid_path", instance="b", paths=["wiki", "wiki/bad.md"])
    assert error["details"]["path"] == "a/archive/editions/bad/1.md"
    assert set(files(two, "a")) == {"bad.md", "good.md", "source.md"} and files(two, "b") == {}

    done = two.ok("register", instance="b", paths=["wiki"])
    assert done["crossed"] == [{"from": "a:good", "to": "b:good", "path": "b/wiki/good.md"}]
    assert done["skipped"]["count"] == 1
    assert done["skipped"]["files"] == [{"path": "wiki/bad.md", "code": "invalid_path", "message": error["message"]}]
    assert set(files(two, "b")) == {"wiki/good.md", "wiki/new.md"}
    assert set(files(two, "a")) == {"bad.md", "source.md"}
    assert files(two, "a")["source.md"]["links"]["about"] == ["bad@1", "b:good"]


def test_a_folder_does_not_pick_one_of_two_identical_arrivals(two, note):
    note(two, "a", "x.md", "Same text")
    (two.root / "a/x.md").unlink()
    two.write("b/wiki/one.md", "Same text")
    two.write("b/wiki/two.md", "Same text")
    done = two.ok("register", instance="b", paths=["wiki"])
    assert "crossed" not in done and "skipped" not in done
    assert {item["path"]: item["status"] for item in done["notes"]} == {"wiki/one.md": "new", "wiki/two.md": "new"}
    assert set(files(two, "a")) == {"x.md"}


def test_a_folder_skips_a_move_if_the_file_changes_during_planning(two, note, monkeypatch):
    note(two, "a", "moving.md", "Registered text")
    (two.root / "b/wiki").mkdir()
    (two.root / "a/moving.md").rename(two.root / "b/wiki/moving.md")
    two.write("b/wiki/new.md", "New text")
    current = register._current

    def edited(storage, instance, path):
        if path == "wiki/moving.md":
            two.write("b/wiki/moving.md", "An edit between the scan and registration")
        return current(storage, instance, path)

    monkeypatch.setattr(register, "_current", edited)
    done = two.ok("register", instance="b", paths=["wiki"])
    assert "crossed" not in done and done["skipped"]["files"][0]["path"] == "wiki/moving.md"
    assert set(files(two, "a")) == {"moving.md"} and set(files(two, "b")) == {"wiki/new.md"}


def test_a_refused_disconnect_gives_no_notes_back(sample, note):
    for folder in (".", "wiki", "wiki/arm", "arm"):
        sample.ok("connect", extension="sample", folder=folder)
    note(sample, "wiki", "x.md")
    before = sample.read("wiki/map.yaml"), sample.read("map.yaml")
    # Without wiki around it the inner instance would have the address arm too.
    sample.fails("disconnect", "invalid_project", address="wiki", merge_into_parent=True)
    assert (sample.read("wiki/map.yaml"), sample.read("map.yaml")) == before
