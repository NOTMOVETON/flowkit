"""User rules through the regular commands for context, assignments and configuration."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from kernel_contexts import DEMO, DEMO_FILES, ordered

from flowkit.kernel.api import dispatch


@pytest.fixture
def rules_file(flowkit_home):
    file = flowkit_home / "config/rules/demo.yaml"
    file.parent.mkdir(parents=True, exist_ok=True)
    return file


def test_applies_between_the_route_and_local_rules(lab, rules_file):
    rules_file.write_text("""\
rules: Common to every design.
skills:
  architecture:
    add: Record the evidence for {{task.question}}.
    replace:
      limits: {file: limits.md}
""")
    (rules_file.parent / "limits.md").write_text("Compare the user's limits.")
    lab.instance("code", """\
project: {code: ../src, rules: ../src/AGENTS.md}
rules: Record only accepted decisions.
skills:
  architecture: {add: Cite the deciding test.}
""")
    response = lab.text("code.discuss.architecture", inputs={"question": "the wire format", "scope": "all"})
    ordered(response, "Compare feasible designs.", "Replacement from the user rules for",
            "Compare the user's limits.", "Hand over a single paragraph.", "Common to every design.",
            "Record the evidence for the wire format.", "Record only accepted decisions.", "Cite the deciding test.",
            "Repository rules", "Treat this checkout as read-only.")
    assert "Identify where the design stops working" not in response
    other = lab.text("code.tools.architecture", inputs={"question": "the wire format"})
    assert "Common to every design." in other and "Record only accepted decisions" not in other
    outside = lab.text("ext:demo.architecture", inputs={"question": "the wire format"})
    assert "Common to every design." in outside and "Record only accepted decisions" not in outside


def test_local_switch_and_replacement_override_user_rules(lab, rules_file):
    rules_file.write_text("""\
skills:
  discuss: false
  architecture:
    replace: {limits: {text: User limit.}}
    use: {audit: research.check}
""")
    lab.instance("code", """\
skills:
  discuss: true
  architecture:
    replace: {limits: {text: Local limit.}}
    use: {audit: research.investigate}
""")
    assert "- `code.discuss`" in lab.text("code")
    assert "- `code.tools.discuss`" not in lab.text("code.tools")
    assert str(rules_file) in lab.fails("open", "skill_disabled", address="ext:demo.discuss")["message"]
    lab.fails("brief", "skill_disabled", address="code.tools.discuss")
    assert "Local limit." in lab.text("code.architecture")
    assert "User limit." in lab.text("code.tools.architecture")
    assert "Reconcile conflicting records." in lab.text("code.architecture.audit")
    assert "Compare the cited wording." in lab.text("ext:demo.architecture.audit")
    shown = lab.ok("rules", instance="code")
    assert shown["extension_rules"]["file"] == str(rules_file)
    assert shown["skills"]["discuss"]["enabled"] is True
    assert shown["skills"]["discuss"]["from"] == "instance.yaml"
    assert shown["skills"]["architecture"]["use"]["audit"]["from"] == "instance.yaml"
    external = lab.ok("rules", instance="code.tools")["skills"]
    assert external["discuss"]["enabled"] is False
    assert external["discuss"]["from"] == str(rules_file)
    assert external["architecture"]["replace"]["limits"]["from"] == str(rules_file)


def test_common_text_is_remembered_across_entries_skills_and_assignments(lab, rules_file):
    rules_file.write_text("rules: Prefer the shorter description.\nskills: {architecture: {add: Cite a result.}}\n")
    rule = "Prefer the shorter description."
    assert rule in lab.text("code", ack=True)
    assert rule not in lab.text("code.tools", ack=True)
    assert rule not in lab.text("ext:demo.architecture")
    assert "Cite a result." in lab.text("ext:demo.architecture")
    assert rule in lab.text("ext:demo.architecture", full=True)
    record = lab.ok("assignments.create", address="ext:demo.architecture", inputs={"question": "Which method?"},
                    request_id="test", child_session="worker", instructions="Use the old format this time.")
    text = lab.text(assignment=record["id"], session="worker", ack=True)
    ordered(text, rule, "Cite a result.", "Use the old format this time.")
    assert rule not in lab.text("code.tools", session="worker")
    rules_file.write_text("rules: Prefer a table.\n")
    assert "Prefer a table." in lab.text("ext:demo.architecture", ack=True)
    assert "Prefer a table." not in lab.text("code.tools")


def test_rules_outlive_installing_a_new_version(lab, rules_file, make_method):
    rules_file.write_text("rules: Preserve this across versions.\n")
    method = make_method({**DEMO, "version": "2.0.0"}, DEMO_FILES)
    lab.ok("install", source=str(method))
    text = (lab.root / "flowkit.yaml").read_text()
    lab.write("flowkit.yaml", text.replace("demo: {version: 1.0.0}", "demo: {version: 2.0.0}"))
    assert lab.ok("extension-rules", extension="demo")["extension"] == "demo@2.0.0"
    assert "Preserve this across versions." in lab.text("code.tools.architecture")


def test_show_append_and_keep_comments(lab, rules_file):
    assert lab.ok("extension-rules", extension="demo")["file"] == str(rules_file)
    assert not rules_file.exists()
    rules_file.write_text("# Common conventions\nrules: {file: common.md}\nskills: {architecture: true}\n")
    source = rules_file.parent / "common.md"
    source.write_text("Original source.\n")
    read = lab.ok("extension-rules", extension="demo")
    assert read["rules"] == {"file": "common.md"}
    common = lab.ok("extension-rules", extension="demo", add="Follow the examples.")
    assert common["rules"] == "Original source.\n\nFollow the examples."
    assert source.read_text() == "Original source.\n"
    assert rules_file.read_text().startswith("# Common conventions\n")
    lab.ok("extension-rules", extension="demo", skill="architecture", add="Use {{task.question}}.")
    shown = lab.ok("extension-rules", extension="demo", skill="architecture", add="Give evidence.")
    assert shown["skills"] == {"architecture": {"add": "Use {{task.question}}.\n\nGive evidence."}}
    assert "skills" not in lab.ok("extension-rules", extension="demo", skill="discuss")
    lab.fails("extension-rules", "unknown_skill", extension="demo", skill="unknown")
    before = rules_file.read_text()
    lab.fails("extension-rules", "invalid_template", extension="demo", skill="architecture", add="{{task.unknown}}")
    assert rules_file.read_text() == before


def test_append_outside_a_project_serializes_edits(lab, rules_file):
    root = lab.root.parent

    def append(text):
        return dispatch("extension-rules", {"extension": "demo", "add": text}, root=root)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(append, ("First rule.", "Second rule.")))
    assert all(result["ok"] for result in results)
    shown = dispatch("extension-rules", {"extension": "demo"}, root=root)
    assert set(shown["rules"].split("\n\n")) == {"First rule.", "Second rule."}
    assert shown["file"] == str(rules_file)
    missing = dispatch("extension-rules", {"extension": "uninstalled"}, root=root)
    assert missing["error"]["code"] == "extension_not_installed"


def test_uses_the_xdg_configuration_folder(tmp_path, monkeypatch):
    monkeypatch.delenv("FLOWKIT_HOME")
    for folder in ("CONFIG", "DATA", "CACHE"):
        monkeypatch.setenv(f"XDG_{folder}_HOME", str(tmp_path / folder.lower()))
    result = dispatch("extension-rules", {"extension": "core", "add": "Follow this convention."}, root=tmp_path)
    file = tmp_path / "config/flowkit/rules/core.yaml"
    assert result["ok"] and result["file"] == str(file)
    assert file.read_text() == "rules: Follow this convention.\n"


def test_approval_is_required_inside_a_project(lab, rules_file):
    lab.ok("revoke")
    lab.fails("extension-rules", "project_not_approved", extension="demo")
    lab.fails("extension-rules", "project_not_approved", extension="core", add="Update all projects.")
    assert not rules_file.exists()


@pytest.mark.parametrize(("yaml", "code"), [
    ("rules: first\nrules: second\n", "invalid_yaml"),
    ("settings: {depth: deep}\n", "invalid_fields"),
    ("skills: null\n", "invalid_value"),
    ("skills: {architecture: null}\n", "invalid_value"),
    ("skills: {architecture: {replace: null}}\n", "invalid_value"),
    ("skills: {architecture: {replace: {handoff: {text: Alternate text}}}}\n", "invalid_replacement"),
    ("skills: {architecture: {add: '{{task.unknown}}'}}\n", "invalid_template"),
    ("rules: {file: ../outside.md}\n", "invalid_path"),
    ("rules: {file: /outside.md}\n", "invalid_path"),
    ("rules: {file: .secrets/input.md}\n", "invalid_path"),
    ("rules: {file: inner/.flowkit/input.md}\n", "invalid_path"),
    ("skills: {architecture: {replace: {limits: {file: .git/message.md}}}}\n", "invalid_path"),
    ("skills: {architecture: {add: {file: missing.md}}}\n", "missing_file"),
])
def test_invalid_rules_are_refused_and_reported(lab, rules_file, yaml, code):
    rules_file.write_text(yaml)
    checked = lab.ok("rules", instance="code", check=True)
    assert not checked["valid"] and checked["extension_rules_file"] == str(rules_file)
    assert (checked["problems"][0]["code"], checked["problems"][0]["details"]["source"]) == (code, str(rules_file))
    lab.fails("open", code, address="ext:demo.architecture")
    lab.fails("extension-rules", code, extension="demo", add="Keep this.")
    assert rules_file.read_text() == yaml


def test_the_check_verifies_the_user_route_in_its_instance(lab, rules_file):
    rules_file.write_text("skills: {architecture: {use: {review: nowhere.check}}}\n")
    assert lab.ok("extension-rules", extension="demo")["skills"]["architecture"]["use"] == {"review": "nowhere.check"}
    checked = lab.ok("rules", instance="code", check=True)
    assert not checked["valid"]
    error = next(item for item in checked["problems"] if item["code"] == "unknown_instance")
    assert error["details"]["source"] == str(rules_file) and "use review" in error["message"]


def test_rule_files_do_not_follow_links(lab, rules_file, tmp_path):
    payload = tmp_path / "outside.md"
    payload.write_text("rules: outside text\n")
    rules_file.symlink_to(payload)
    lab.fails("extension-rules", "invalid_path", extension="demo", add="Rejected.")
    rules_file.unlink()
    rules_file.write_text("rules: {file: linked.md}\n")
    link = rules_file.parent / "linked.md"
    for create in (link.symlink_to, link.hardlink_to):
        create(payload)
        lab.fails("open", "invalid_path", address="code")
        link.unlink()
    assert payload.read_text() == "rules: outside text\n"


def test_rules_folder_does_not_follow_links(lab, rules_file, tmp_path):
    outside = tmp_path / "other-rules"
    outside.mkdir()
    rules_file.parent.rmdir()
    rules_file.parent.symlink_to(outside, target_is_directory=True)
    root = lab.root.parent
    result = dispatch("extension-rules", {"extension": "demo", "add": "Rejected."}, root=root)
    assert result["error"]["code"] == "invalid_path"
    assert not list(outside.iterdir())
