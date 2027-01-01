"""What sessions know about an instance goes along when its folder is moved and connected again."""

from __future__ import annotations

import shutil

import pytest

from flowkit.kernel import api
from flowkit.kernel.sessions import homes


def run(lab, session, command, **args):
    result = api.dispatch(command, args, session=session, root=lab.root)
    assert result["ok"], result
    return result


def refused(lab, session, instance, path):
    result = api.dispatch("register", {"instance": instance, "paths": [path]}, session=session, root=lab.root)
    return None if result["ok"] else result["error"]["code"]


@pytest.fixture
def busy(lab, note):
    """Session ``s2`` follows ``a``, carries a work and wrote a note there; an edit of the owner waits, and so does
    a notice in each instance."""
    note("n.md")
    note("near.md")
    note("far.md", instance="b")
    lab.ok("link", instance="a", note="near", relation="based_on", targets=["b:far"])
    lab.ok("link", instance="b", note="far", relation="based_on", targets=["a:near"])
    for path in ("a/near.md", "b/far.md"):
        lab.write(path, "two\n")
        lab.ok("register", instance=path[0], paths=[path[2:]])
    lab.write("a/n.md", "owner\n")
    run(lab, "s2", "check")
    run(lab, "s2", "follow", instance="a")
    run(lab, "s2", "set", instance="a", target="works.x", changes=["title=X", "status=active"])
    lab.write("a/own.md", "one\n")
    run(lab, "s2", "register", instance="a", paths=["own.md"])
    run(lab, "s2", "describe", instance="a", note="own", on_change="notify")
    return lab


def move(lab, old, new, address=None):
    """Move a folder and do what the message about it advises."""
    (lab.root / new).parent.mkdir(exist_ok=True)
    (lab.root / old).rename(lab.root / new)
    [broken] = [item for item in lab.status()["broken"] if item["path"] == old]
    assert f"flowkit connect sample@1.0.0 {new}" in broken["reason"]["message"]
    lab.ok("disconnect", address=address or old)
    return lab.ok("connect", extension="sample", folder=new)


def targets(lab, instance):
    return [item["target"] for item in lab.ok("notices", instance=instance)["notices"]]


@pytest.mark.parametrize("new, address", [("deep/a", "a"), ("c", "c")])
def test_everything_kept_for_a_folder_follows_it(busy, new, address):
    lab = busy
    answer = move(lab, "a", new)
    assert answer.get("addresses_changed") == ({"a": "c"} if address == "c" else None)
    if address == "c":
        assert answer["stale_references"] == {"a": 1}
        lab.ok("relink", old="a", new="c")
    assert targets(lab, address) == ["b:far"] and targets(lab, "b") == [f"{address}:near"]
    assert [item["why"] for item in run(lab, "s2", "follow")["bound"]] == ["follow", "work", "wrote"]
    assert refused(lab, "s2", address, "n.md") == "changed_outside"
    lab.write(f"{new}/near.md", "agent\n")
    assert refused(lab, "s2", address, "near.md") is None, "The session has looked at this instance before"
    lab.write(f"{new}/own.md", "answer\n")
    assert "answer" in run(lab, "s2", "changed", path=f"{new}/own.md")["text"]


def test_news_that_was_not_told_yet_is_told_after_the_move(busy):
    busy.write("a/own.md", "answer\n")
    busy.ok("accept", instance="a", notes=["own"])
    move(busy, "a", "c")
    assert "+answer" in run(busy, "s2", "changed", path="c/own.md")["text"]


def test_the_folder_may_come_back_and_be_corrected_by_hand(busy):
    move(busy, "a", "c")
    (busy.root / "c").rename(busy.root / "a")
    busy.write("flowkit.yaml", busy.read("flowkit.yaml").replace("- c\n", "- a\n"))
    assert run(busy, "s2", "check", instance="a")["instances"][0]["changed"] == [
        {"path": "n.md", "id": "n", "outside": True}]
    assert targets(busy, "a") == ["b:far"] and len(run(busy, "s2", "follow")["bound"]) == 3


def test_a_warning_at_the_new_place_outlives_what_was_known_before(lab):
    lab.write("a/n.md", "one\n")
    run(lab, "s2", "register", instance="a", paths=["n.md"])
    (lab.root / "a").rename(lab.root / "c")
    lab.write("flowkit.yaml", lab.read("flowkit.yaml").replace("- a\n", "- c\n"))
    lab.write("c/n.md", "owner\n")
    # The plugin asks for the state of the file before anything has noticed the move.
    assert "outside" in run(lab, "s2", "note-status", path=str(lab.root / "c/n.md"), before_edit=True)
    assert refused(lab, "s2", "c", "n.md") == "changed_outside"


def test_the_same_folder_connected_again_keeps_what_it_had(busy):
    busy.ok("disconnect", address="a")
    assert "addresses_changed" not in busy.ok("connect", extension="sample", folder="a")
    assert targets(busy, "a") == ["b:far"] and len(run(busy, "s2", "follow")["bound"]) == 3
    assert refused(busy, "s2", "a", "n.md") == "changed_outside"


def nothing_followed(lab, address):
    return not run(lab, "s2", "follow")["bound"] and not targets(lab, address)


def test_a_copy_takes_nothing_from_the_original(busy):
    shutil.copytree(busy.root / "a", busy.root / "c")
    busy.ok("connect", extension="sample", folder="c")
    assert not targets(busy, "c") and targets(busy, "a") == ["b:far"]
    assert {item["instance"] for item in run(busy, "s2", "follow")["bound"]} == {"a"}


def test_another_instance_takes_nothing_from_one_that_is_gone(busy):
    """Its notes have the same ids, but other texts."""
    shutil.copytree(busy.root / "a", busy.root / "c")
    busy.ok("connect", extension="sample", folder="c")
    busy.write("c/near.md", "three\n")
    busy.ok("accept", instance="c", notes=["near"])
    busy.ok("disconnect", address="c")
    shutil.rmtree(busy.root / "a")
    busy.ok("disconnect", address="a")
    (busy.root / "c").rename(busy.root / "d")
    busy.ok("connect", extension="sample", folder="d")
    assert nothing_followed(busy, "d")


def test_a_choice_between_two_folders_is_no_guess(busy):
    shutil.copytree(busy.root / "a", busy.root / "c")
    busy.ok("connect", extension="sample", folder="c")
    for address in ("a", "c"):
        busy.ok("disconnect", address=address)
    shutil.rmtree(busy.root / "a")
    (busy.root / "c").rename(busy.root / "d")
    busy.ok("connect", extension="sample", folder="d")
    assert nothing_followed(busy, "d")


def test_a_new_instance_with_the_same_notes_is_another_one(lab, note):
    note("n.md")
    run(lab, "s2", "follow", instance="a")
    shutil.rmtree(lab.root / "a")
    lab.ok("disconnect", address="a")
    lab.ok("connect", extension="sample", folder="c")
    note("n.md", instance="c")
    lab.ok("check")
    assert nothing_followed(lab, "c")


def test_an_instance_may_move_to_where_another_one_was(busy):
    busy.ok("disconnect", address="b")
    shutil.rmtree(busy.root / "b")
    busy.ok("disconnect", address="a")
    (busy.root / "a").rename(busy.root / "b")
    busy.ok("connect", extension="sample", folder="b")
    assert len(run(busy, "s2", "follow")["bound"]) == 3
    assert refused(busy, "s2", "b", "n.md") == "changed_outside"


def test_an_instance_is_known_by_the_notes_it_took_over(lab, note):
    note("inner/n.md")
    connected = lab.ok("connect", extension="sample", folder="a/inner")
    assert connected["transferred"]["notes"] == 1
    assert move(lab, "a/inner", "c", address="a.inner")["addresses_changed"] == {"a.inner": "c"}


@pytest.mark.parametrize("command", ["check", "register"])
def test_both_maps_recognize_their_folders_after_handover(lab, note, monkeypatch, command):
    """Use only the map match, as when moving between filesystems."""
    monkeypatch.setattr(homes, "_stamp", lambda instance: "")
    note("kept.md", "Remains in a\n")
    note("leaving.md", "Moves into b\n")
    note("existing.md", "Remains in b\n", instance="b")
    for address in ("a", "b"):
        run(lab, "s2", "follow", instance=address)

    (lab.root / "a/leaving.md").rename(lab.root / "b/leaving.md")
    if command == "check":
        [checked] = lab.ok(command, instance="a")["instances"]
        assert checked["crossed"][0]["to"] == "b:leaving"
    else:
        assert lab.ok(command, instance="b", paths=["leaving.md"])["crossed"][0]["to"] == "b:leaving"

    assert move(lab, "a", "c")["addresses_changed"] == {"a": "c"}
    assert move(lab, "b", "d")["addresses_changed"] == {"b": "d"}
    assert {item["instance"] for item in run(lab, "s2", "follow")["bound"]} == {"c", "d"}


def test_reconnection_refreshes_both_maps_for_another_move(lab, note, monkeypatch):
    monkeypatch.setattr(homes, "_stamp", lambda instance: "")
    note("kept.md", "Remains in a\n")
    note("inner/first.md", "Moves into inner\n")
    lab.ok("connect", extension="sample", folder="a/inner")
    lab.ok("disconnect", address="a.inner")
    note("inner/second.md", "Added while disconnected\n")

    reconnected = lab.ok("connect", extension="sample", folder="a/inner")
    assert reconnected["reconnected"] and reconnected["transferred"]["notes"] == 1
    assert move(lab, "a/inner", "c", address="a.inner")["addresses_changed"] == {"a.inner": "c"}
    assert move(lab, "a", "d")["addresses_changed"] == {"a": "d"}


def test_merge_into_parent_refreshes_the_receiving_map(lab, note, monkeypatch):
    monkeypatch.setattr(homes, "_stamp", lambda instance: "")
    note("kept.md", "Remains in a\n")
    lab.ok("connect", extension="sample", folder="a/inner")
    lab.write("a/inner/note.md", "In inner\n")
    lab.ok("register", instance="a.inner", paths=["note.md"])
    assert lab.ok("disconnect", address="a.inner", merge_into_parent=True)["transferred"]["notes"] == 1

    assert move(lab, "a", "c")["addresses_changed"] == {"a": "c"}


@pytest.mark.parametrize("changed_map", [False, True])
def test_seen_state_and_presence_follow_an_empty_or_changed_map(lab, note, changed_map):
    if changed_map:
        note("n.md")
    run(lab, "s2", "set", instance="a", target="works.task", changes=["title=Seen title", "now=Seen note"])
    if changed_map:
        lab.write("a/map.yaml", lab.read("a/map.yaml").replace("id: n", "id: another"))
    assert move(lab, "a", "c")["addresses_changed"] == {"a": "c"}
    assert run(lab, "s3", "state", instance="c")["open_in_another_session"] == ["works.task"]
    assert run(lab, "s2", "set", instance="c", target="works.task", changes=["title=New title"])["fields"] == {
        "title": "New title"}
    refused = api.dispatch("set", {"instance": "c", "target": "works.task", "changes": ["title=Third title"]},
                           session="s3", root=lab.root)
    assert refused["error"]["code"] == "field_changed"


def test_recreated_empty_instance_does_not_inherit_bindings(lab):
    run(lab, "s2", "follow", instance="a")
    instance_text = lab.read("a/instance.yaml")
    shutil.rmtree(lab.root / "a")
    lab.ok("disconnect", address="a")
    lab.write("c/instance.yaml", instance_text)

    assert "addresses_changed" not in lab.ok("connect", extension="sample", folder="c")
    assert nothing_followed(lab, "c")
