import pytest

from flowkit.kernel.api import Kernel
from flowkit.kernel.errors import KernelError


def load(workspace, user):
    return Kernel(workspace.root, user).project()


def instance(workspace, path, extra="", extension="sample"):
    workspace.write(f"{path}/instance.yaml", f"format: 1\nextension: {extension}\n{extra}")


def declare(workspace, *instances, extensions="sample: {version: 1.0.0}"):
    lines = "".join(f"  - {item}\n" for item in instances)
    workspace.write("flowkit.yaml", f"format: 2\nextensions: {{{extensions}}}\ninstances:\n{lines}")


def test_addresses_follow_nesting_of_connected_folders(sample):
    declare(sample, "deep/arm/tool", "robotics", "{path: robotics/x/arm, name: рука}", "robotics/x/arm/grip", ".",
            "deep/arm")
    for path in ("deep/arm/tool", "robotics", "robotics/x/arm", "robotics/x/arm/grip", ".", "deep/arm"):
        instance(sample, path)
    assert sample.addresses() == {
        ".": "sample", "robotics": "robotics", "robotics/x/arm": "robotics.рука",
        "robotics/x/arm/grip": "robotics.рука.grip", "deep/arm": "arm", "deep/arm/tool": "arm.tool"}


def test_equal_names_are_refused_only_among_siblings(sample):
    declare(sample, "a/x", "b/x")
    instance(sample, "a/x")
    instance(sample, "b/x")
    sample.fails("status", "invalid_project")
    declare(sample, "a", "a/x", "b/x")
    instance(sample, "a")
    assert set(sample.addresses().values()) == {"a", "a.x", "x"}


def test_split_uses_the_longest_address(sample, user):
    declare(sample, "robotics", "robotics/check")
    instance(sample, "robotics")
    instance(sample, "robotics/check")
    project = load(sample, user)
    found, skill = project.split("robotics.check.investigate")
    assert (found.address, skill) == ("robotics.check", "investigate")
    assert project.split("robotics.check")[1] == ""
    assert project.split("robotics.investigate.check")[1] == "investigate.check"
    target = project.target("ext:research.investigate")
    assert (target.instance, target.extension_id, target.skill) == (None, "research", "investigate")
    assert project.target("robotics.investigate").extension_id == "sample"
    for address, code in (("none.x", "unknown_instance"), ("a..b", "invalid_address"), ("ext:x", "invalid_address")):
        with pytest.raises(KernelError) as caught:
            project.target(address)
        assert caught.value.code == code


def test_split_stops_at_a_broken_instance(sample, user):
    declare(sample, "robotics", "robotics/arm")
    instance(sample, "robotics")
    instance(sample, "robotics/arm", extension="missing")
    with pytest.raises(KernelError) as caught:
        load(sample, user).split("robotics.arm.investigate")
    assert caught.value.code == "broken_instance"
    assert caught.value.details["reason"]["code"] == "extension_not_declared"


@pytest.mark.parametrize(("rule", "seen"), [
    ("all", {"x", "y"}), ("none", set()), ("{only: [x]}", {"x"}), ("{except: [x]}", {"y"}),
])
def test_visibility(sample, user, rule, seen):
    declare(sample, "a")
    instance(sample, "a", f"extensions: {rule}\n")
    project = load(sample, user)
    own = project.instance("a")
    assert {item for item in ("x", "y") if project.visible(own, item)} == seen
    assert project.visible(own, "sample") and project.visible(own, "core")


@pytest.mark.parametrize(("extra", "code"), [
    ("unknown: 1\n", "invalid_fields"),
    ("extensions: some\n", "invalid_instance"),
    ("state: {none: false}\n", "invalid_instance"),
    ("skills: {none: false}\n", "invalid_instance"),
    ("skills: {investigate: {replace: {order: {text: x}}}}\n", "invalid_replacement"),
    ("skills: {investigate: {replace: {method: {file: none.md}}}}\n", "missing_file"),
    ("skills: {investigate: {add: {file: none.md}}}\n", "missing_file"),
    ("skills: {investigate: {use: {check: a.check}}}\n", "invalid_use"),
    ("skills: {investigate: {use: {other: check}}}\n", "invalid_use"),
    ("rules: {file: ../../../secret.md}\n", "path_not_approved"),
    ("settings: {depth: abyssal}\n", "schema_validation"),
    ("settings: {none: 1}\n", "unknown_setting"),
    ("types: {report: {description: Mine}}\n", "invalid_instance"),
    ("types: {note: {description: Mine}}\n", "invalid_instance"),
    ("types: {t: {description: Mine, template: none.md}}\n", "missing_file"),
    ("types: {t: {description: Mine, on_change: {operation: none}}}\n", "invalid_instance"),
    ("places: {state: ..}\n", "invalid_instance"),
    ("places: {state: archive}\n", "invalid_instance"),
    ("places: {archive: ../../../out}\n", "path_not_approved"),
])
def test_one_broken_instance_does_not_stop_the_others(sample, extra, code):
    declare(sample, "good", "bad")
    instance(sample, "good")
    instance(sample, "bad", extra)
    assert sample.addresses() == {"good": "good"}
    assert sample.reason("bad") == code


def test_every_documented_key_is_accepted(sample, tmp_path, user):
    outside = tmp_path / "firmware"
    (outside / "docs").mkdir(parents=True)
    (outside / "AGENTS.md").write_text("Repository rules\n")
    declare(sample, "a")
    sample.write("a/rules/method.md", "Local method\n")
    sample.write("a/templates/meeting.md", "# Meeting\n")
    instance(sample, "a", """\
description: Arm controller
project: {code: ../../firmware, docs: ../../firmware/docs, rules: ../../firmware/AGENTS.md}
rules: Local rules
settings: {depth: deep}
extensions: {except: [other]}
places: {state: data/state, archive: data/archive}
state: {works: false}
skills:
  investigate:
    add: Extra rule
    replace: {method: {file: rules/method.md}}
    use: {review: ext:other.review, again: a.check}
  check: false
types:
  meeting: {description: Notes, when: After a call, template: templates/meeting.md, on_change: notify}
""")
    node = sample.status()["instances"][0]
    assert {item["code"] for item in node["warnings"]} == {"path_not_approved"} and len(node["warnings"]) == 3
    sample.ok("allow-path", path=str(outside))
    assert "warnings" not in sample.status()["instances"][0]
    own = load(sample, user).instance("a")
    assert own.facts["docs"] == outside / "docs"
    assert own.places["state"] == sample.root / "a/data/state"
    assert own.description == "Arm controller"
    assert own.config.skills["investigate"].replace == {"method": {"file": "rules/method.md"}}
    assert own.config.skills["check"].enabled is False
    sample.ok("revoke-path", path=str(outside))
    assert sample.status()["instances"][0]["warnings"]


def test_missing_unreadable_and_misplaced_instances(sample):
    declare(sample, "ok", "gone", "ok/state/inner", ".")
    instance(sample, "ok")
    instance(sample, "ok/state/inner")
    sample.write("instance.yaml", "format: 7\n")
    status = sample.status()
    assert [item["address"] for item in status["instances"]] == ["ok"]
    assert {item["address"]: item["reason"]["code"] for item in status["broken"]} == {
        "gone": "missing_file", "ok.inner": "invalid_location", ".": "invalid_instance"}
    sample.ok("disconnect", address=".")
    assert sample.yaml("flowkit.yaml")["instances"] == ["ok", "gone", "ok/state/inner"]


@pytest.mark.parametrize(("text", "code"), [
    ("format: 1\n", "invalid_project"),
    ("format: 2\nextra: 1\n", "invalid_fields"),
    ("format: 2\nextensions: {core: {version: 1.0.0}}\n", "invalid_project"),
    ("format: 2\nextensions: {x: {version: 1.0.0, path: y}}\n", "invalid_fields"),
    ("format: 2\nextensions: {x: {source: y}}\n", "invalid_fields"),
    ("format: 2\ninstances: [../x]\n", "invalid_path"),
    ("format: 2\ninstances: [.flowkit/x]\n", "invalid_path"),
    ("format: 2\ninstances: [a, a/]\n", "invalid_project"),
    ("format: 2\ninstances: [my notes]\n", "invalid_name"),
    ("format: 2\ninstances: [{path: a, name: x.y}]\n", "invalid_name"),
    ("format: 2\nsearch: {external: true}\n", "schema_validation"),
    ("format: 2\nsearch: {http: {url: x}}\n", "schema_validation"),
])
def test_invalid_project_files(project, text, code):
    project.write("flowkit.yaml", text)
    project.fails("status", code)
