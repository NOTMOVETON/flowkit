import pytest


def links(workspace, instance, path):
    return workspace.yaml(f"{instance}/map.yaml")["files"][path].get("links", {})


def edit_instance(workspace, folder, line):
    workspace.write(f"{folder}/instance.yaml", workspace.read(f"{folder}/instance.yaml") + line + "\n")


def test_links_across_the_project(two, note):
    note(two, "a", "x.md", about="Subject")
    note(two, "a", "z.md")
    note(two, "b", "y.md", type="claim")
    done = two.ok("link", instance="b", note="y.md", relation="based_on", targets=["a:x", "a:z"])
    assert done["added"] == ["a:x", "a:z"] and links(two, "b", "y.md") == {"based_on": ["a:x", "a:z"]}
    again = two.ok("link", instance="b", note="y", relation="based_on", targets=["a:x"])
    assert again["added"] == [] and again["links"] == {"based_on": ["a:x", "a:z"]}
    two.ok("link", instance="a", note="z", relation="about", targets=["a:x", "x"])
    assert links(two, "a", "z.md") == {"about": ["x"]}
    shown = two.ok("links", instance="a", ref="x")
    assert shown["outgoing"] == []
    assert shown["incoming"] == [
        {"relation": "about", "note": "z", "type": "note", "path": "a/z.md"},
        {"relation": "based_on", "note": "b:y", "type": "claim", "path": "b/y.md"}]
    assert two.ok("links", instance="a", ref="b:y")["outgoing"][0] == {
        "relation": "based_on", "note": "x", "type": "note", "about": "Subject", "path": "a/x.md"}


def test_incoming_links_follow_changed_maps(two, note):
    note(two, "a", "x.md")
    note(two, "b", "y.md")
    assert two.ok("links", instance="a", ref="x")["incoming"] == []
    assert (two.root / ".flowkit/maps.json").is_file()
    two.ok("link", instance="b", note="y", relation="about", targets=["a:x"])
    assert len(two.ok("links", instance="a", ref="x")["incoming"]) == 1
    text = two.read("b/map.yaml")
    two.write("b/map.yaml", text.replace("- a:x", "- a:gone"))
    assert two.ok("links", instance="a", ref="x")["incoming"] == []
    two.write("b/map.yaml", text)
    two.write(".flowkit/maps.json", "damaged")
    assert len(two.ok("links", instance="a", ref="x")["incoming"]) == 1


def test_relations_and_their_types(two, note):
    note(two, "a", "n.md")
    note(two, "a", "r.md", type="report")
    note(two, "b", "c.md", type="claim")
    assert two.ok("link", instance="a", note="n", relation="supports", targets=["r"])["added"] == ["r"]
    error = two.fails("link", "relation_mismatch", instance="a", note="r", relation="supports", targets=["n"])
    assert error["details"]["types"] == {"from": "sample.report", "to": "core.note"}
    # The relation comes from the extension of the target.
    two.ok("link", instance="a", note="n", relation="contradicts", targets=["b:c"])
    two.fails("link", "unknown_relation", instance="a", note="n", relation="contradicts", targets=["r"])
    two.fails("link", "unknown_relation", instance="a", note="n", relation="likes", targets=["r"])


def test_a_failed_link_changes_nothing(two, note):
    note(two, "a", "x.md")
    note(two, "a", "y.md")
    before = two.read("a/map.yaml")
    for targets, code in ((["y@1", "none"], "unknown_note"), (["y", "z:y"], "unknown_instance"),
                          (["y", "a b"], "invalid_note_reference"), (["x"], "invalid_request"),
                          (["y@2"], "edition_unavailable")):
        two.fails("link", code, instance="a", note="x", relation="about", targets=targets)
    two.fails("link", "not_registered", instance="a", note="w", relation="about", targets=["y"])
    assert two.read("a/map.yaml") == before and not (two.root / "a/archive").exists()


def test_unlink(two, note):
    note(two, "a", "x.md")
    note(two, "a", "y.md")
    two.ok("link", instance="a", note="x", relation="about", targets=["y"])
    two.ok("forget", instance="a", note="y", force=True)
    two.fails("unlink", "unknown_link", instance="a", note="x", relation="about", targets=["y", "z"])
    assert two.ok("unlink", instance="a", note="x", relation="about", targets=["a:y"])["links"] == {}
    assert links(two, "a", "x.md") == {}


def test_a_pinned_edition_is_archived_and_deleted_with_its_last_pin(two, note):
    note(two, "a", "x.md", "First\n")
    for name in ("p", "q"):
        note(two, "b", f"{name}.md")
        two.ok("link", instance="b", note=name, relation="based_on", targets=["a:x@1"])
    kept = two.root / "a/archive/editions/x/1.md"
    assert kept.read_text() == "First\n"
    changed = note(two, "a", "x.md", "Second\n")
    assert changed["dependents"] == [{"note": "b:p", "relation": "based_on", "pinned": 1},
                                     {"note": "b:q", "relation": "based_on", "pinned": 1}]
    old = two.ok("read", instance="b", ref="a:x@1")
    assert old["archived"] is True and old["file"] == str(kept)
    assert (old["edition"], old["current_edition"]) == (1, 2)
    current = two.ok("read", instance="b", ref="a:x")
    assert current["edition"] == 2 and "current_edition" not in current
    assert two.ok("read", instance="b", ref="a:x@2")["file"] == str(two.root / "a/x.md")
    two.fails("read", "edition_unavailable", instance="b", ref="a:x@3")
    assert "deleted_editions" not in two.ok("unlink", instance="b", note="p", relation="based_on", targets=["a:x@1"])
    assert kept.exists()
    assert two.ok("forget", instance="b", note="q")["deleted_editions"] == ["a:x@1"]
    assert not kept.parent.exists()
    two.fails("link", "edition_unavailable", instance="b", note="p", relation="based_on", targets=["a:x@1"])


def test_a_pin_needs_the_registered_text(one, note):
    note(one, "a", "x.md", "First\n")
    note(one, "a", "y.md")
    one.write("a/x.md", "Edited\n")
    found = one.ok("read", instance="a", ref="x@1")
    assert found["status"] == "changed" and found["copy"] and found["file"].endswith(".flowkit/shadow/a/x")
    one.ok("link", instance="a", note="y", relation="about", targets=["x@1"])
    assert one.read("a/archive/editions/x/1.md") == "First\n"
    one.fails("read", "unknown_note", instance="a", ref="z@1")


def test_a_reused_id_does_not_reuse_pinned_editions(one, note):
    note(one, "a", "x.md", "First\n")
    note(one, "a", "y.md")
    one.ok("link", instance="a", note="y", relation="about", targets=["x@1"])
    one.ok("forget", instance="a", note="x", force=True)
    assert note(one, "a", "x.md", "Another note\n")["edition"] == 2
    assert one.ok("read", instance="a", ref="x@1")["archived"] is True


def test_nothing_is_deleted_while_a_map_is_unreadable(two, note):
    note(two, "a", "x.md")
    note(two, "a", "y.md")
    two.ok("link", instance="a", note="y", relation="about", targets=["x@1"])
    two.write("b/map.yaml", "format: 9\n")
    assert "deleted_editions" not in two.ok("unlink", instance="a", note="y", relation="about", targets=["x@1"])
    two.write("b/map.yaml", "format: 1\n")
    [found] = two.ok("problems", instance="a")["instances"]
    assert [item["edition"] for item in found["unpinned_editions"]] == ["x@1"]


def test_a_broken_instance_still_pins(two, note):
    note(two, "a", "x.md")
    note(two, "a", "y.md")
    note(two, "b", "z.md")
    two.ok("link", instance="b", note="z", relation="about", targets=["a:x@1"])
    two.ok("link", instance="a", note="y", relation="about", targets=["x@1"])
    two.write("b/instance.yaml", "format: 1\nextension: gone\n")
    two.ok("unlink", instance="a", note="y", relation="about", targets=["x@1"])
    assert (two.root / "a/archive/editions/x/1.md").exists()


def test_references_of_other_stores_keep_editions_and_ids(one, note, monkeypatch):
    from flowkit.kernel import api
    from flowkit.kernel.storage.api import HeldRef, parse_ref

    note(one, "a", "x.md")
    note(one, "a", "y.md")
    one.ok("link", instance="a", note="y", relation="about", targets=["x@1"])
    held = lambda project: [HeldRef("a", parse_ref("x@1"), "work calc")]  # noqa: E731
    monkeypatch.setattr(api.state, "setup", lambda kernel: kernel.reference_sources.append(held), raising=False)
    assert "deleted_editions" not in one.ok("unlink", instance="a", note="y", relation="about", targets=["x@1"])
    error = one.fails("describe", "id_in_use", instance="a", note="x", id="z")
    assert error["details"]["used_by"] == ["work calc"]


def test_visibility(two, note):
    note(two, "a", "x.md", about="Private")
    note(two, "b", "y.md")
    two.ok("link", instance="b", note="y", relation="about", targets=["a:x"])
    edit_instance(two, "b", "extensions: none")
    for command, args in (("read", {"ref": "a:x"}), ("links", {"ref": "a:x"}),
                          ("link", {"note": "y", "relation": "based_on", "targets": ["a:x"]})):
        assert two.fails(command, "not_visible", instance="b", **args)["details"]["extension"] == "sample"
    assert two.ok("links", instance="b", ref="y")["outgoing"] == [
        {"relation": "about", "note": "a:x", "problem": "not_visible"}]
    [found] = two.ok("problems", instance="b")["instances"]
    assert found["dangling_links"][0]["reason"] == "not_visible"
    assert two.ok("read", instance="a", ref="b:y")["status"] == "unchanged"


def test_read_follows_a_moved_note(two, note):
    note(two, "a", "x.md")
    (two.root / "a/x.md").rename(two.root / "a/renamed.md")
    found = two.ok("read", instance="b", ref="a:x")
    assert (found["status"], found["path"], found["file"]) == ("moved", "renamed.md", str(two.root / "a/renamed.md"))
    (two.root / "a/renamed.md").unlink()
    found = two.ok("read", instance="b", ref="a:x")
    assert found["status"] == "missing" and "file" not in found
    two.fails("read", "unknown_note", instance="b", ref="a:none")


def test_prose_links_without_relation_and_broken_ones(two, note):
    note(two, "a", "reports/Обзор.md")
    note(two, "a", "sources/log.md")
    note(two, "b", "Claim One.md")
    two.write("a/plain.txt", "not registered")
    two.write("a/later.md", "not registered")
    text = ("[o](Обзор.md) [again](../reports/Обзор.md) [[log]] [[claim one|c]] [[LOG]]\n"
            "[b](../../b/Claim%20One.md#x) [t](../plain.txt) [[later]] [gone](gone.md) [[nowhere]]\n"
            "[out](../../../other/x.md) [self](main.md) [url](https://a.b)\n")
    done = note(two, "a", "reports/main.md", text)
    assert done["unlinked_prose"] == [{"target": "обзор", "link": "Обзор.md", "line": 1},
                                      {"target": "log", "link": "[[log]]", "line": 1},
                                      {"target": "b:claim-one", "link": "[[claim one]]", "line": 1}]
    assert done["broken_prose"] == [{"link": "gone.md", "line": 2, "reason": "missing"},
                                    {"link": "[[nowhere]]", "line": 2, "reason": "missing"}]
    two.ok("link", instance="a", note="main", relation="about", targets=["обзор", "log@1", "b:claim-one"])
    again = two.ok("register", instance="a", paths=["reports/main.md"])["notes"][0]
    assert again["status"] == "unchanged" and "unlinked_prose" not in again and again["broken_prose"]


def test_wikilinks_prefer_the_own_instance(two, note):
    note(two, "a", "same.md")
    note(two, "b", "same.md")
    assert note(two, "a", "x.md", "[[same]]")["unlinked_prose"][0]["target"] == "same"
    note(two, "b", "d/twice.md")
    note(two, "b", "e/twice.md", id="other")
    found = note(two, "a", "y.md", "[[twice]] [[e/twice]] [[other]]")
    assert [item["target"] for item in found["unlinked_prose"]] == ["b:twice", "b:other"]
    note(two, "b", "f/dup.md", id="one")
    note(two, "b", "g/dup.md", id="two")
    assert note(two, "a", "z.md", "[[dup]]")["broken_prose"][0]["reason"] == "ambiguous"


def test_prose_that_points_to_the_old_path_of_a_moved_note(two, note):
    note(two, "a", "old.md")
    note(two, "a", "x.md", "[o](old.md) [[old]]")
    note(two, "b", "y.md", "\n[o](../a/old.md)")
    note(two, "a", "named.md", id="key")
    note(two, "a", "z.md", "[[named]] [[key]]")
    (two.root / "a/old.md").rename(two.root / "a/new.md")
    (two.root / "a/named.md").rename(two.root / "a/other.md")
    [result] = two.ok("check", instance="a")["instances"]
    stale = {item["id"]: item["stale_prose"] for item in result["moved"]}
    assert stale == {"old": [{"note": "x", "link": "old.md", "line": 1},
                             {"note": "b:y", "link": "../a/old.md", "line": 2}],
                     "key": [{"note": "z", "link": "[[named]]", "line": 1}]}


def test_map_lists_folders_and_notes(one, note):
    note(one, "a", "reports/x.md", type="report", about="X")
    note(one, "a", "reports/deep/y.md")
    note(one, "a", "sources/z.md")
    full = one.ok("map", instance="a")
    assert full["folders"][0] == {"path": "reports", "about": "Finished reports", "files": 2}
    assert [item["path"] for item in full["files"]] == ["reports/deep/y.md", "reports/x.md", "sources/z.md"]
    part = one.ok("map", instance="a", folder="reports", type="report")
    assert part["files"] == [{"path": "reports/x.md", "id": "x", "type": "report", "about": "X", "edition": 1}]
    assert [item["path"] for item in part["folders"]] == ["reports"]
    limited = one.ok("map", instance="a", limit=1)
    assert len(limited["files"]) == 1 and limited["total"] == 3
    one.fails("map", "schema_validation", instance="a", limit=0)


def test_types(one):
    edit_instance(one, "a", "types: {meeting: {description: A meeting, when: After a call}}")
    found = one.ok("types", instance="a")
    types = {item["name"]: item for item in found["types"]}
    assert types["note"]["defined_by"] == "core" and types["meeting"]["defined_by"] == "instance"
    assert types["meeting"]["when"] == "After a call"
    assert types["report"]["template"].endswith("/sample/1.0.0/templates/report.md")
    relations = {item["name"]: item for item in found["relations"]}
    assert relations["supports"] == {"name": "supports", "defined_by": "sample", "description": "Evidence",
                                     "from": ["core.note"], "to": ["sample.report"]}
    assert "from" not in relations["based_on"]


def test_problems(two, note):
    note(two, "a", "x.md", "[[y]] [gone](gone.md)")
    note(two, "a", "y.md")
    note(two, "a", "drafts/lonely.md")
    note(two, "b", "z.md")
    note(two, "a", "lost.md")
    two.ok("link", instance="b", note="z", relation="about", targets=["a:lost", "a:y"])
    two.ok("forget", instance="a", note="lost", force=True)
    two.write("a/archive/editions/y/7.md", "Nobody needs it")
    two.write("a/x.md", "[[y]] [gone](gone.md) edited")
    note(two, "a", "away.md")
    (two.root / "a/away.md").unlink()
    [found] = two.ok("problems", instance="a")["instances"]
    assert found == {
        "instance": "a", "broken_prose": [{"note": "x", "link": "gone.md", "line": 1, "reason": "missing"}],
        "unlinked_prose": [{"note": "x", "target": "y", "link": "[[y]]", "line": 1}],
        "isolated": ["away", "lonely", "x"], "changed": ["x.md"], "missing": ["away.md"],
        "unregistered": ["lost.md"], "undescribed_folders": ["drafts"],
        "unpinned_editions": [{"edition": "y@7", "file": str(two.root / "a/archive/editions/y/7.md")}]}
    everything = two.ok("problems", all=True)
    assert [item["instance"] for item in everything["instances"]] == ["a", "b"] and "broken" not in everything
    assert everything["instances"][1]["dangling_links"] == [
        {"note": "z", "relation": "about", "target": "a:lost", "reason": "unknown_note"}]
    two.write("b/instance.yaml", "format: 1\nextension: gone\n")
    assert two.ok("problems")["broken"][0]["address"] == "b"
    two.fails("problems", "invalid_request", instance="a", all=True)


@pytest.mark.parametrize("command", ["read", "links"])
def test_malformed_references(one, command):
    one.fails(command, "invalid_note_reference", instance="a", ref="a b")


def test_the_archive_may_lie_outside_the_project(sample, note, tmp_path):
    outside = tmp_path / "elsewhere"
    sample.ok("allow-path", path=str(outside))
    sample.write("a/instance.yaml", f"format: 1\nextension: sample\nplaces: {{archive: {outside}/kept}}\n")
    sample.ok("connect", extension="sample", folder="a")
    note(sample, "a", "x.md", "First\n")
    note(sample, "a", "y.md")
    sample.ok("link", instance="a", note="y", relation="about", targets=["x@1"])
    assert (outside / "kept/editions/x/1.md").read_text() == "First\n"
    sample.ok("unlink", instance="a", note="y", relation="about", targets=["x@1"])
    assert not (outside / "kept/editions/x").exists()


def test_command_line_forms(one, capsys):
    from flowkit.adapters.cli import main

    one.write("a/x.md", "x")
    one.write("a/y.md", "y")
    for line in ("check a", "register a x.md y.md --type note", "link a x about y@1", "links a y", "read a y@1",
                 "describe a x --about Short --on-change {hint: Look}", "map a --limit 1", "types a", "problems --all",
                 "unlink a x about y@1", "revert a x", "accept a x", "forget a x"):
        words = line.split(" ", 6) if "{" in line else line.split()
        assert main(["--root", str(one.root), *words]) == 0, capsys.readouterr()


def test_problems_lists_types_and_relations_that_are_gone(two, make_extension, note):
    note(two, "b", "x.md", type="claim")
    note(two, "b", "y.md", type="claim")
    note(two, "b", "z.md")
    two.ok("link", instance="b", note="y", relation="contradicts", targets=["x"])
    two.ok("link", instance="b", note="z", relation="about", targets=["x"])
    two.ok("link", instance="b", note="z", relation="contradicts", targets=["y"])
    two.ok("describe", instance="b", note="y", type="note")
    [found] = two.ok("problems", instance="b")["instances"]
    assert found["unfit_links"] == [
        {"note": "z", "relation": "contradicts", "target": "y", "reason": "relation_mismatch"}]
    assert "unknown_types" not in found
    two.ok("install", source=str(make_extension("second-new", id="second", version="2.0.0", types={}, relations={})))
    two.ok("upgrade", extension="second")
    [found] = two.ok("problems", instance="b")["instances"]
    assert found["unknown_types"] == [{"note": "x", "type": "claim"}]
    assert [(item["note"], item["reason"]) for item in found["unfit_links"]] == [
        ("y", "unknown_relation"), ("z", "unknown_relation")]
    two.ok("describe", instance="b", note="x", type="note")
    for name, target in (("y", "x"), ("z", "y")):
        two.ok("unlink", instance="b", note=name, relation="contradicts", targets=[target])
    assert not {"unknown_types", "unfit_links"} & set(two.ok("problems", instance="b")["instances"][0])


def test_an_unavailable_edition_says_what_can_work(one, note):
    note(one, "a", "big.md", "x" * (16 * 1024 * 1024 + 1))
    note(one, "a", "y.md")
    link = {"instance": "a", "note": "y", "relation": "about"}
    assert "without an edition" in one.fails("link", "edition_unavailable", targets=["big@1"], **link)["message"]
    one.ok("link", targets=["big"], **link)
    note(one, "a", "x.md", "First\n")
    (one.root / ".flowkit/shadow/a/x").unlink()
    one.write("a/x.md", "Second\n")
    message = one.fails("link", "edition_unavailable", targets=["x@1"], **link)["message"]
    assert "register the present text" in message
    one.ok("accept", instance="a", notes=["x"])
    one.ok("link", targets=["x@2"], **link)
    assert "Only the current edition" in one.fails("link", "edition_unavailable", targets=["x@1"], **link)["message"]


def test_a_lost_file_without_a_copy_is_not_to_be_accepted(one, note):
    note(one, "a", "x.md")
    (one.root / ".flowkit/shadow/a/x").unlink()
    (one.root / "a/x.md").unlink()
    message = one.fails("revert", "no_shadow", instance="a", notes=["x"])["message"]
    assert "forget" in message and "accept" not in message


def test_only_problems_reports_links_beyond_visibility(two, note, monkeypatch):
    from flowkit.kernel.storage import prose_index

    note(two, "a", "private.md", "Contents never shown", id="hidden-alias", about="Not supplied")
    two.write("a/unregistered.md", "Not visible either")
    edit_instance(two, "b", "extensions: none")
    text = ("[x](../../other.md) [web](https://example.org) [anchor](#part)\n"
            "[x](../a/private.md) [[private]]\n"
            "[x](../a/unregistered.md) [x](../a/unknown.md)\n"
            "[x](%2e%2e/%2e%2e/escaped.md) [[../../not-here]]\n"
            "[x](../.secrets/no-probe) [x](../.flowkit/store.sqlite3)\n"
            "[x](/root/path) `[x](../../code.md)` [x](//example.org/file)")
    done = note(two, "b", "source.md", text)
    assert "broken_prose" not in done and "unlinked_prose" not in done
    before = two.read("b/map.yaml")
    read_text = prose_index.read_text

    def read_source(root, path):
        assert path == "b/source.md"
        return read_text(root, path)

    monkeypatch.setattr(prose_index, "read_text", read_source)
    monkeypatch.setattr(prose_index, "path_exists", lambda *args: pytest.fail("probed a target"))
    [shown] = two.ok("problems", instance="b")["instances"]
    assert shown["broken_prose"] == [
        {"note": "source", "link": link, "line": line, "reason": reason}
        for link, line, reason in [
            ("../../other.md", 1, "outside"), ("../a/private.md", 2, "not_visible"),
            ("[[private]]", 2, "not_visible"), ("../a/unregistered.md", 3, "not_visible"),
            ("../a/unknown.md", 3, "not_visible"), ("../../escaped.md", 4, "outside"),
            ("[[../../not-here]]", 4, "outside"), ("../.secrets/no-probe", 5, "not_visible"),
            ("../.flowkit/store.sqlite3", 5, "not_visible")]]
    assert "unlinked_prose" not in shown and "hidden-alias" not in str(shown)
    assert two.read("b/map.yaml") == before and two.read("b/source.md") == text


def test_a_link_is_checked_from_the_note_even_in_a_project_report(two, note):
    note(two, "a", "item.md", "[source](../b/source.md)")
    note(two, "b", "source.md", "[x](../a/item.md) [[item]]")
    edit_instance(two, "b", "extensions: none")
    result = {item["instance"]: item for item in two.ok("problems")["instances"]}
    assert result["a"]["unlinked_prose"][0]["target"] == "b:source"
    assert [item["reason"] for item in result["b"]["broken_prose"]] == ["not_visible", "not_visible"]


def test_a_path_in_prose_does_not_follow_symbolic_links(one, note):
    external = one.root.parent / "other"
    external.mkdir()
    (external / "outside").write_text("elsewhere")
    (one.root / "a/link").symlink_to(external, target_is_directory=True)
    (one.root / "a/direct").symlink_to(external / "outside")
    one.write("a/here/file", "a local resource")
    note(one, "a", "x.md", "[x](link/outside) [y](direct) [z](here/file) [folder](here/)")
    [shown] = one.ok("problems", instance="a")["instances"]
    assert [(item["link"], item["reason"]) for item in shown["broken_prose"]] == [
        ("link/outside", "missing"), ("direct", "missing")]
