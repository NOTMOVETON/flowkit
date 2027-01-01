"""The command ``rules``: the configuration in effect with its origins, and the check of instance.yaml."""

import pytest

FULL = """\
format: 1
extension: demo
description: The published format
rules: Record decisions.
project: {code: ../src, docs: ../none}
extensions: {only: [study]}
places: {archive: old}
skills:
  discuss: false
  architecture:
    add: {file: rules/add.md}
    replace: {options: {text: "Compare designs of {{task.question}}."}}
    use: {proof: research.check}
types: {memo: {description: A short memo}}
"""


@pytest.fixture
def full(lab):
    lab.write("code/instance.yaml", FULL)
    lab.write("code/rules/add.md", "Keep it short.\n")
    return lab


def checked(lab, text=None, instance="code"):
    if text is not None:
        lab.write(f"{instance}/instance.yaml", text)
    result = lab.ok("rules", instance=instance, check=True)
    assert result["valid"] is not bool(result["problems"])
    return [item["code"] for item in result["problems"]]


def test_everything_in_effect_has_an_origin(full):
    shown = full.ok("rules", instance="code")
    assert shown["file"] == str(full.root / "code/instance.yaml") and shown["extension"] == "demo@1.0.0"
    assert shown["description"] == {"value": "The published format", "from": "instance.yaml"}
    assert shown["rules"] == {"text": "Record decisions.", "from": "instance.yaml"}
    assert shown["extensions"] == {"rule": {"only": ["study"]}, "from": "instance.yaml", "visible": ["demo", "study"]}
    assert shown["places"]["state"] == {"path": str(full.root / "code/state"), "from": "default"}
    assert shown["places"]["archive"] == {"path": str(full.root / "code/old"), "from": "instance.yaml"}
    assert shown["project"]["code"] == {"path": str(full.root / "src"), "from": "instance.yaml"}
    assert shown["project"]["docs"]["usable"] is False
    assert shown["types"] == {"memo": {"description": "A short memo", "from": "instance.yaml"}}
    assert shown["skills"]["discuss"] == {
        "enabled": False, "from": "instance.yaml", "use": {"architecture": {"target": "architecture",
                                                                            "from": "extension"}}}
    assert shown["skills"]["architecture"] == {
        "enabled": True, "add": {"file": "rules/add.md", "from": "instance.yaml"},
        "replace": {"options": {"text": "Compare designs of {{task.question}}.", "from": "instance.yaml"}},
        "use": {"proof": {"target": "research.check", "from": "instance.yaml"}}}


def test_what_the_extension_gives_is_named_too(lab):
    lab.ok("settings", address="research", name="depth", value="deep")
    shown = lab.ok("rules", instance="research")
    assert shown["settings"]["depth"]["value"] == "deep" and shown["settings"]["depth"]["from"] == "instance.yaml"
    assert set(shown["settings"]["depth"]["defaults"].values()) == {"normal"}
    lab.ok("settings", address="research", name="depth", unset=True)
    shown = lab.ok("rules", instance="research")
    assert shown["settings"]["depth"]["from"] == "extension" and "value" not in shown["settings"]["depth"]
    assert shown["extensions"]["rule"] == "all" and shown["extensions"]["from"] == "default"


def test_a_valid_file_passes_with_warnings(full):
    result = full.ok("rules", instance="code", check=True)
    assert result["valid"] is True and result["problems"] == []
    [warning] = result["warnings"]
    assert warning["code"] == "missing_file"


def test_all_problems_are_reported_at_once(lab):
    text = """\
format: 1
extension: demo
colour: red
extensions: some
project: {code: 5}
places: {state: ., archive: old}
settings: {width: 1}
rules: {file: none.md}
state: {works: maybe}
skills:
  dance: false
  discuss: {use: {architecture: research.check, gone: nowhere.check, wrong: research.none, bad: single}}
  architecture:
    add: {file: missing.md}
    replace: {limits: {text: Fine}, handoff: {text: Unused}}
types: {note: {description: Taken}}
"""
    found = checked(lab, text)
    problems = lab.ok("rules", instance="code", check=True)["problems"]
    messages = "\n".join(item["message"] for item in problems)
    for fragment in ("colour", "extensions must be", "project code", "'width'",
                     "state works", "no skill dance", "assembly 'handoff'", "already defines types: note",
                     "places state"):
        assert fragment in messages, fragment
    assert found.count("missing_file") == 2
    # One malformed route hides the other rules of that skill, and they come up once it is right.
    assert "bad must be <address>.<skill>" in messages
    fixed = text.replace(", bad: single", "")
    checked(lab, fixed)
    messages = "\n".join(item["message"] for item in lab.ok("rules", instance="code", check=True)["problems"])
    assert "already uses the names architecture" in messages
    assert "skills discuss use gone: No instance has the address" in messages
    assert "skills discuss use wrong: research has no skill 'none'" in messages


def test_a_broken_instance_is_checked(lab):
    assert checked(lab, "format: 1\nextension: [") == ["invalid_yaml"]
    assert checked(lab, "format: 1\n") == ["invalid_fields"]
    assert checked(lab, "format: 7\nextension: none\n") == ["invalid_instance", "extension_not_declared"]
    lab.fails("rules", "broken_instance", instance="code")
    lab.fails("rules", "unknown_instance", instance="nowhere", check=True)
    assert checked(lab, "format: 1\nextension: demo\n") == []


def test_placeholders_and_routes_are_followed(lab):
    unknown = "skills: {architecture: {replace: {options: {text: \'{{task.colour}}\'}}}}\n"
    assert checked(lab, "format: 1\nextension: demo\n" + unknown) == ["invalid_template"]
    cycle = "format: 1\nextension: demo\nskills: {architecture: {use: {again: code.architecture.again}}}\n"
    assert checked(lab, cycle) == ["route_cycle"]
    hidden = "format: 1\nextension: demo\nextensions: none\nskills: {architecture: {use: {x: research.check}}}\n"
    assert checked(lab, hidden) == ["not_visible"]


def test_an_incompatible_change_operation_is_reported_without_disabling_the_instance(sample):
    sample.ok("connect", extension="sample", folder="a")
    sample.write("a/instance.yaml", """\
format: 1
extension: sample
types:
  journal: {description: Short entries, on_change: {operation: record}}
  summary: {description: A summary, on_change: {operation: record}}
""")
    checked = sample.ok("rules", instance="a", check=True)
    assert checked["valid"] is False
    assert [item["code"] for item in checked["problems"]] == ["invalid_instance", "invalid_instance"]
    assert [item["details"] for item in checked["problems"]] == [
        {"field": f"types {type_name} on_change", "operation": "record",
         "fields": ["edition", "event", "id", "path", "name"]}
        for type_name in ("journal", "summary")
    ]
    assert sample.ok("rules", instance="a")["types"]["journal"]["on_change"] == {"operation": "record"}
    sample.write("a/n.md", "A note.\n")
    assert sample.ok("register", instance="a", paths=["n.md"])["notes"][0]["edition"] == 1
    assert "invalid_rules" not in sample.ok("problems", instance="a")["instances"][0]


def test_a_change_operation_can_require_settings_and_system_inputs(project, make_extension):
    extension = make_extension(files={"contracts/record.yaml": """\
required: [path, id, event, edition, depth, root]
properties: {path: Path, id: Id, event: Event, edition: {type: integer}, depth: {type: string}}
settings: {depth: normal}
system: {root: project.root}
"""})
    project.ok("install", source=str(extension))
    project.ok("connect", extension="sample", folder="a")
    project.write("a/instance.yaml", """\
format: 1
extension: sample
types:
  journal: {description: A short entry, on_change: {operation: record}}
""")
    assert project.ok("rules", instance="a", check=True)["valid"] is True
    project.write("a/ideas/n.md", "A note.\n")
    project.ok("register", instance="a", paths=["ideas/n.md"])
    rule = {"operation": "record"}
    for target in ("n", "ideas"):
        assert project.ok("describe", instance="a", note=target, about="Ideas", on_change=rule)["on_change"] == rule
    assert "invalid_rules" not in project.ok("problems", instance="a")["instances"][0]


def test_an_unapproved_project_shows_nothing(lab):
    lab.ok("revoke")
    lab.fails("rules", "project_not_approved", instance="code")
    lab.fails("rules", "project_not_approved", instance="code", check=True)


def test_a_missing_file_is_named_with_its_field(lab):
    lab.write("code/instance.yaml", "format: 1\nextension: demo\nrules: {file: rules/none.md}\nskills:\n"
              "  architecture: {add: {file: more.md}, replace: {options: {file: gone.md}}}\n")
    problems = lab.ok("rules", instance="code", check=True)["problems"]
    messages = [item["message"] for item in problems if item["code"] == "missing_file"]
    assert len(messages) == 3
    for field, file in (("rules", "rules/none.md"), ("add", "more.md"), ("replace options", "gone.md")):
        assert any(field in message and file in message for message in messages), (field, messages)
