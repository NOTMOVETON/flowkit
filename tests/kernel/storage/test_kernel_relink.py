"""Stored references after an address changed: reports, the command ``relink`` and what ``problems`` says."""

from pathlib import Path

import pytest
import yaml

from flowkit.kernel.io import content


@pytest.fixture
def moved(project, make_extension, note):
    """``wiki`` around ``wiki/arm`` was disconnected, so ``wiki.arm`` became ``arm`` and references dangle."""
    project.ok("install", source=str(make_extension(state={"works": "core.works"})))
    for folder in ("wiki", "wiki/arm", "notes"):
        project.ok("connect", extension="sample", folder=folder)
    note(project, "wiki.arm", "motor.md")
    note(project, "wiki.arm", "gear.md")
    note(project, "notes", "plan.md")
    project.ok("link", instance="notes", note="plan", relation="about", targets=["wiki.arm:motor@1", "wiki.arm:gear"])
    project.ok("set", instance="notes", target="works.live",
               changes=["title=Live", "materials+=wiki.arm:motor", "materials+=plan"])
    project.ok("set", instance="notes", target="works.old", changes=["title=Old", "materials+=wiki.arm:gear"])
    project.ok("set", instance="notes", target="works.old", changes=["status=done", "outcome=Done"])
    project.report = project.ok("disconnect", address="wiki")
    return project


def snapshot(workspace):
    return {path: path.read_bytes() for path in workspace.root.rglob("*") if path.is_file()
            and ".flowkit" not in path.parts}


def test_changed_addresses_come_with_their_references(moved):
    assert moved.report["addresses_changed"] == {"wiki.arm": "arm"}
    assert moved.report["stale_references"] == {"wiki.arm": 4}
    # Taking the folder in again makes the references right once more, and there are none to the short address.
    again = moved.ok("connect", extension="sample", folder="wiki")
    assert (again["addresses_changed"], again["stale_references"]) == ({"arm": "wiki.arm"}, {"arm": 0})
    assert "lost_addresses" not in moved.ok("problems", instance="notes")["instances"][0]


def test_relink_corrects_every_stored_reference(moved):
    [found] = moved.ok("problems", instance="notes")["instances"]
    assert found["lost_addresses"] == [
        {"address": "wiki.arm", "links": 2, "materials": 2, "relink": "relink wiki.arm arm"}]
    assert len(found["dangling_links"]) == 2
    result = moved.ok("relink", human=False, old="wiki.arm", new="arm")
    assert (result["from"], result["to"], result["references"]) == ("wiki.arm", "arm", 4)
    assert [(item["instance"], item["kind"], item["references"]) for item in result["changed"]] == [
        ("notes", "links", 2), ("notes", "works", 1), ("notes", "closed works", 1)]
    assert "unresolved" not in result and "not_checked" not in result
    assert moved.yaml("notes/map.yaml")["files"]["plan.md"]["links"] == {"about": ["arm:motor@1", "arm:gear"]}
    assert moved.yaml("notes/state/works.yaml")["works"]["live"]["materials"] == ["arm:motor", "plan"]
    assert yaml.safe_load(moved.read("notes/archive/works.yaml"))["works"]["old"]["materials"] == ["arm:gear@1"]
    [found] = moved.ok("problems", instance="notes")["instances"]
    assert "lost_addresses" not in found and "dangling_links" not in found
    assert moved.ok("relink", old="wiki.arm", new="arm")["references"] == 0


def test_a_pinned_edition_stays_pinned(moved):
    moved.ok("relink", old="wiki.arm", new="arm")
    moved.write("wiki/arm/motor.md", "Another text\n")
    moved.ok("register", instance="arm", paths=["motor.md"])
    kept = moved.ok("read", instance="notes", ref="arm:motor@1")["file"]
    assert Path(kept).read_text() == "Text of motor.md\n"
    assert moved.fails("describe", "id_in_use", instance="arm", note="motor", id="engine")


def test_references_in_the_instance_itself_become_local(moved, note):
    note(moved, "arm", "local.md")
    moved.write("wiki/arm/map.yaml", moved.read("wiki/arm/map.yaml").replace(
        "id: local\n", "id: local\n    links: {about: [wiki.arm:motor, motor]}\n"))
    moved.ok("relink", old="wiki.arm", new="arm")
    assert moved.yaml("wiki/arm/map.yaml")["files"]["local.md"]["links"] == {"about": ["motor"]}


def test_what_still_leads_nowhere_is_named(moved):
    moved.ok("forget", instance="arm", note="gear")
    assert moved.ok("relink", old="wiki.arm", new="arm")["unresolved"] == [
        {"reference": text, "reason": "unknown_note"} for text in ("arm:gear", "arm:gear@1")]


def test_what_relink_refuses(moved):
    before = snapshot(moved)
    moved.fails("relink", "unknown_instance", old="wiki.arm", new="nowhere")
    moved.fails("relink", "invalid_request", old="notes", new="arm")
    moved.fails("relink", "invalid_address", old="not an address", new="arm")
    assert snapshot(moved) == before
    moved.write("wiki/arm/map.yaml", "format: 9\n")
    before = snapshot(moved)
    assert not moved.call("relink", old="wiki.arm", new="arm")["ok"]
    assert snapshot(moved) == before


def test_a_failed_write_puts_everything_back(moved, monkeypatch):
    before, real, written = snapshot(moved), content.write_bytes, []

    def write(root, path, data, **options):
        written.append(path)
        if len(written) == 3:
            raise OSError(28, "No space left on device")
        real(root, path, data, **options)

    monkeypatch.setattr(content, "write_bytes", write)
    moved.fails("relink", "file_error", old="wiki.arm", new="arm")
    assert len(written) > 3 and snapshot(moved) == before


def test_problems_suggests_only_what_is_certain(moved, note):
    note(moved, "notes", "motor.md")  # the acting instance is never meant
    moved.ok("connect", extension="sample", folder="other/arm", name="spare")
    note(moved, "spare", "motor.md")
    [lost] = moved.ok("problems", instance="notes")["instances"][0]["lost_addresses"]
    assert lost["relink"] == "relink wiki.arm arm"  # the same last name comes first
    moved.write("flowkit.yaml", moved.read("flowkit.yaml").replace("wiki/arm", "{path: wiki/arm, name: hand}"))
    [lost] = moved.ok("problems", instance="notes")["instances"][0]["lost_addresses"]
    assert "relink" not in lost and lost["links"] == 2


def test_problems_follows_a_renamed_instance(two, note):
    note(two, "b", "x.md")
    note(two, "a", "y.md")
    two.ok("link", instance="a", note="y", relation="about", targets=["b:x"])
    config = two.yaml("flowkit.yaml")
    config["instances"] = ["a", {"path": "b", "name": "better"}]
    two.write("flowkit.yaml", yaml.safe_dump(config))
    [found] = two.ok("problems", instance="a")["instances"]
    assert found["lost_addresses"] == [{"address": "b", "links": 1, "relink": "relink b better"}]


ROUTES = """\
format: 1
extension: sample
skills:  # ours
  investigate:
    use:
      second: wiki.arm.check  # the arm
      deep: wiki.arm.investigate.check
      near: notes.check
      once: ext:sample.check
"""


def test_routes_follow_the_address(moved):
    moved.write("notes/instance.yaml", ROUTES)
    [found] = moved.ok("problems", instance="notes")["instances"]
    assert found["lost_addresses"] == [
        {"address": "wiki.arm", "links": 2, "materials": 2, "routes": 2, "relink": "relink wiki.arm arm"}]
    result = moved.ok("relink", old="wiki.arm", new="arm")
    assert result["references"] == 6
    assert {"instance": "notes", "kind": "routes", "file": str(moved.root / "notes/instance.yaml"),
            "references": 2} in result["changed"]
    # The comment behind the shorter target keeps its column.
    assert moved.read("notes/instance.yaml") == ROUTES.replace("wiki.arm.check  #", "arm.check       #").replace(
        "wiki.arm.", "arm.")
    assert "Not available" not in moved.ok("open", address="notes.investigate")["text"]
    assert "lost_addresses" not in moved.ok("problems", instance="notes")["instances"][0]
    # Connecting the outer folder again counts the routes as stale references too.
    again = moved.ok("connect", extension="sample", folder="wiki")
    assert again["stale_references"] == {"arm": 6}


def test_a_route_alone_is_enough_to_find_the_address(two):
    two.write("a/instance.yaml", "format: 1\nextension: sample\n"
              "skills: {investigate: {use: {x: old.b.investigate.check, y: nowhere.none}}}\n")
    assert two.ok("problems", instance="a")["instances"][0]["lost_addresses"] == [
        {"address": "nowhere", "routes": 1}, {"address": "old.b", "routes": 1, "relink": "relink old.b b"}]


def test_routes_that_work_or_cannot_be_read_are_left_alone(two):
    two.write("a/instance.yaml", "format: 1\nextension: sample\nskills: {check: {use: {x: b.investigate.check}}}\n")
    before = two.read("a/instance.yaml")
    # b.investigate reads like an address, but the route leads to a skill.
    assert two.ok("relink", old="b.investigate", new="b")["references"] == 0
    assert two.read("a/instance.yaml") == before
    two.write("a/instance.yaml", "format: 1\nextension: sample\nrules: {file: none.md}\n"
              "skills: {check: {use: {x: gone.check}}}\n")
    result = two.ok("relink", old="gone", new="b")
    [item] = result["not_checked"]
    assert (item["instance"], item["problem"]["code"]) == ("a", "missing_file") and result["references"] == 0


def test_the_copy_of_a_registered_text_moves_along(moved):
    file = moved.write("wiki/arm/motor.md", "Edited meanwhile\n")
    assert moved.call("revert", instance="arm", notes=["motor"])["ok"] is False
    result = moved.ok("relink", old="wiki.arm", new="arm")
    assert result["copies_moved"] == 2
    assert not (moved.root / ".flowkit/shadow/wiki.arm").exists()
    moved.ok("revert", instance="arm", notes=["motor"])
    assert file.read_text() == "Text of motor.md\n"
