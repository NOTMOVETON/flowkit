"""Configured paths: links are followed before a path is checked, and places belong to one instance."""

import shlex
import subprocess

import pytest


@pytest.fixture
def outside(project, tmp_path):
    """A folder outside the project and a link ``out`` in the project that leads to it."""
    folder = tmp_path / "outside"
    folder.mkdir()
    (project.root / "out").symlink_to(folder)
    return folder


def test_a_link_does_not_hide_a_working_folder_outside(project, outside, make_extension):
    make_extension("outside/evil")
    error = project.fails("connect", "path_not_approved", extension="./out/evil", folder="a")
    assert str(outside / "evil") in error["message"]
    project.write("flowkit.yaml", "format: 2\nextensions: {sample: {path: out/evil}}\ninstances: [a]\n")
    project.write("a/instance.yaml", "format: 1\nextension: sample\n")
    assert project.reason("a") == "path_not_approved"
    project.ok("approve", path=str(project.root / "out/evil"))
    assert project.status()["broken"] == []


def test_a_link_does_not_hide_a_source_outside(sample, outside, make_extension):
    make_extension("outside/other", id="other")
    sample.write("flowkit.yaml", "format: 2\nextensions: {other: {version: 1.0.0, source: out/other}}\n")
    [failed] = sample.fails("sync", "sync_failed")["details"]["extensions"]
    assert failed["problem"]["code"] == "path_not_approved"


@pytest.mark.parametrize(("extra", "code"), [
    ("rules: {file: ../out/rules.md}\n", "path_not_approved"),
    ("skills: {check: {add: {file: ../out/rules.md}}}\n", "path_not_approved"),
    ("types: {t: {description: Mine, template: ../out/rules.md}}\n", "path_not_approved"),
    ("places: {state: ../out/state}\n", "path_not_approved"),
    ("places: {archive: inner}\n", "path_not_approved"),
])
def test_a_link_does_not_hide_a_file_or_place_outside(sample, outside, extra, code):
    (outside / "rules.md").write_text("Secret")
    sample.ok("connect", extension="sample", folder="a")
    (sample.root / "a/inner").symlink_to(outside)
    sample.write("a/instance.yaml", f"format: 1\nextension: sample\n{extra}")
    assert sample.reason("a") == code
    sample.ok("allow-path", path=str(outside))
    assert sample.status()["broken"] == []


@pytest.mark.parametrize("fact", ["code: ../out", "docs: ../out/docs", "rules: ../out/rules.md"])
def test_a_link_does_not_hide_a_project_fact_outside(sample, outside, fact):
    (outside / "docs").mkdir()
    (outside / "rules.md").write_text("Secret")
    sample.ok("connect", extension="sample", folder="a")
    sample.write("a/instance.yaml", f"format: 1\nextension: sample\nproject: {{{fact}}}\n")
    [node] = sample.status()["instances"]
    assert [item["code"] for item in node["warnings"]] == ["path_not_approved"]
    assert "Secret" not in sample.ok("open", address="a", full=True)["text"]


def test_the_instructions_of_the_project_follow_the_same_rule(project, outside):
    (outside / "rules.md").write_text("Secret")
    project.write("flowkit.yaml", "format: 2\ninstructions: {file: out/rules.md}\n")
    result = project.call("open")
    assert "Secret" not in str(result) and "path_not_approved" in str(result)


@pytest.mark.parametrize("place", ["../.git/x", "../.flowkit/arch", "../loose", "../b/state", "../b", "inner/state",
                                   "inner", "inner/deep", ".git/x"])
def test_a_place_lies_in_its_own_instance(sample, place):
    for folder in ("a", "b", "a/inner"):
        sample.ok("connect", extension="sample", folder=folder)
    sample.write("a/instance.yaml", f"format: 1\nextension: sample\nplaces: {{archive: {place}}}\n")
    assert sample.reason("a") in ("invalid_instance", "invalid_location")
    assert {"b", "a.inner"} <= set(sample.addresses().values())


@pytest.mark.parametrize("theirs", ["kept", "kept/deep", "."])
def test_two_instances_never_share_a_place(sample, tmp_path, theirs):
    outside = tmp_path / "elsewhere"
    sample.ok("allow-path", path=str(outside))
    text = "format: 1\nextension: sample\nplaces: {archive: %s}\n"
    sample.write("a/instance.yaml", text % (outside / "kept"))
    sample.ok("connect", extension="sample", folder="a")
    sample.write("b/instance.yaml", text % (outside / theirs))
    sample.fails("connect", "invalid_location", extension="sample", folder="b")
    assert sample.addresses() == {"a": "a"}


def test_flowkits_own_folders_are_never_a_place(sample, flowkit_home):
    sample.ok("connect", extension="sample", folder="a")
    sample.ok("allow-path", path=str(flowkit_home.parent / "elsewhere"))
    sample.fails("allow-path", "invalid_path", path=str(flowkit_home / "config"))
    sample.write("a/instance.yaml", f"format: 1\nextension: sample\nplaces: {{state: {flowkit_home}/config}}\n")
    assert sample.reason("a") == "invalid_path"


def test_the_suggested_approval_works(sample, tmp_path, monkeypatch):
    """Whatever is configured, the command in the message is one that a person can run."""
    folder = tmp_path / "elsewhere"
    (folder / "AGENTS.md").write_text("Rules")
    sample.ok("connect", extension="sample", folder="a")
    for extra, suggested in ((f"rules: {{file: {folder}/AGENTS.md}}", folder / "AGENTS.md"),
                             (f"places: {{state: {folder}/new/state}}", folder),
                             (f"places: {{state: {tmp_path}/fresh/state}}", tmp_path / "fresh/state"),
                             (f"rules: {{file: {tmp_path}/rules.md}}", tmp_path / "rules.md"),
                             (f"rules: {{file: {tmp_path}/my texts/rules.md}}", tmp_path / "my texts/rules.md")):
        sample.write("a/instance.yaml", f"format: 1\nextension: sample\n{extra}\n")
        message = sample.status()["broken"][0]["reason"]["message"]
        prepare, _, command = message.partition("approve it with: ")[2].rpartition("flowkit ")
        assert command == f"allow-path {shlex.quote(str(suggested))}"
        subprocess.run(["sh", "-c", f"{prepare} true"], check=True)
        sample.ok("allow-path", path=str(suggested))
        assert sample.status()["broken"] == []
        sample.ok("revoke-path", path=str(suggested))


def test_an_approved_file_opens_nothing_else(sample, tmp_path):
    folder = tmp_path / "elsewhere"
    for name in ("one.md", "two.md"):
        (folder / name).write_text(name)
    sample.ok("allow-path", path=str(folder / "one.md"))
    sample.ok("connect", extension="sample", folder="a")
    sample.write("a/instance.yaml", f"format: 1\nextension: sample\nrules: {{file: {folder}/one.md}}\n")
    assert sample.status()["broken"] == []
    # Editors replace a file when they save it.
    (folder / "new").write_text("changed")
    (folder / "new").rename(folder / "one.md")
    assert sample.status()["broken"] == []
    sample.write("a/instance.yaml", f"format: 1\nextension: sample\nrules: {{file: {folder}/two.md}}\n")
    assert sample.reason("a") == "path_not_approved"


@pytest.mark.parametrize("private", [".flowkit", "a/.git", ".secrets"])
def test_instance_rules_cannot_read_private_files(sample, private):
    sample.ok("connect", extension="sample", folder="a")
    sample.ok("connect", extension="core", folder="b")
    secret = sample.write(f"{private}/test-rules.md", "synthetic-private-rule-body")
    (sample.root / "a/link.md").symlink_to(secret)
    for file in ("link.md", f"../{private}/test-rules.md"):
        config = f"format: 1\nextension: sample\nrules: {{file: {file}}}\n"
        sample.write("a/instance.yaml", config)
        assert sample.reason("a") == "invalid_path"
        checked = sample.ok("rules", instance="a", check=True)
        assert not checked["valid"] and checked["problems"][0]["code"] == "invalid_path"
        error = sample.fails("open", "broken_instance", address="a")
        assert "synthetic-private-rule-body" not in str((error, checked, sample.status()))
        assert sample.read("a/instance.yaml") == config
        assert sample.ok("open", address="b")["ok"]
    sample.write("a/rules.md", "ordinary-rule-body")
    sample.write("a/instance.yaml", "format: 1\nextension: sample\nrules: {file: rules.md}\n"
                 "places: {state: local/state, archive: local/archive}\n")
    assert "ordinary-rule-body" in sample.ok("open", address="a", full=True)["text"]
    assert sample.ok("rules", instance="a")["places"]["state"]["path"].endswith("/a/local/state")


def test_a_private_spelling_cannot_be_hidden_by_a_link(sample):
    sample.ok("connect", extension="sample", folder="a")
    rules = sample.write("a/rules.md", "ordinary-rule-body")
    (sample.root / ".flowkit/link.md").symlink_to(rules)
    sample.write("a/instance.yaml", "format: 1\nextension: sample\nrules: {file: ../.flowkit/link.md}\n")
    assert sample.reason("a") == "invalid_path"


def test_project_instructions_and_repository_rules_do_not_expose_private_files(sample):
    sample.ok("connect", extension="sample", folder="a")
    sample.write(".flowkit/test-rules.md", "synthetic-private-rule-body")
    sample.write("a/instance.yaml", "format: 1\nextension: sample\nproject: {rules: ../.flowkit/test-rules.md}\n")
    [warning] = sample.status()["instances"][0]["warnings"]
    assert warning["code"] == "invalid_path"
    assert "synthetic-private-rule-body" not in sample.ok("open", address="a", full=True)["text"]
    project_config = sample.read("flowkit.yaml")
    sample.write("flowkit.yaml", project_config + "instructions: {file: .flowkit/test-rules.md}\n")
    [warning] = sample.status()["warnings"]
    assert warning["code"] == "invalid_path"
    assert "synthetic-private-rule-body" not in str(sample.fails("open", "invalid_path"))
