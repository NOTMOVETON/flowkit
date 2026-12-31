import os
import shutil
import subprocess

import pytest

from flowkit.kernel import api
from flowkit.kernel.project.mapfile import render_map


def test_connect_into_a_new_folder(sample):
    result = sample.ok("connect", human=False, extension="sample", folder="robotics")
    assert result == {"ok": True, "address": "robotics", "path": "robotics", "extension": "sample@1.0.0",
                      "reconnected": False, "initialize": "ext:core.initialize", "initialize_from": "robotics"}
    assert sample.yaml("robotics/instance.yaml") == {"format": 1, "extension": "sample"}
    assert sample.read("robotics/map.yaml") == (
        "format: 1\nfolders:\n  reports:\n    about: Finished reports\n  sources:\n    about: Source records\n"
        "files: {}\n")
    assert (sample.root / "robotics/state").is_dir()
    config = sample.yaml("flowkit.yaml")
    assert config["instances"] == ["robotics"]
    assert config["extensions"]["sample"]["version"] == "1.0.0"
    assert config["extensions"]["sample"]["source"].endswith("sample-src")


def test_connect_into_a_folder_with_content(sample):
    note = sample.write("notes/idea.md", "An idea\n")
    sample.write("notes/state/old.md", "Old\n")
    result = sample.ok("connect", extension="sample", folder="notes", name="ideas")
    assert result["address"] == "ideas"
    assert {item["code"] for item in result["notices"]} == {"existing_content", "existing_place"}
    assert note.read_text() == "An idea\n" and sample.read("notes/state/old.md") == "Old\n"
    assert sample.yaml("flowkit.yaml")["instances"] == [{"path": "notes", "name": "ideas"}]


def test_connect_at_the_project_root(sample):
    assert sample.ok("connect", extension="sample", folder=".")["address"] == "sample"
    assert sample.ok("connect", extension="sample", folder="part")["address"] == "part"
    assert sample.addresses() == {".": "sample", "part": "part"}


def test_disconnect_keeps_the_folder_and_reconnect_picks_it_up(sample):
    sample.ok("connect", extension="sample", folder="a")
    sample.write("a/instance.yaml", "format: 1\nextension: sample\nsettings: {depth: deep}  # ours\n")
    sample.write("a/map.yaml", "format: 1\nfolders: {}\nfiles: {}\n")
    assert sample.ok("disconnect", address="a") == {"ok": True, "address": "a", "path": "a", "connected": False,
                                                      "extension_removed": "sample"}
    assert sample.yaml("flowkit.yaml") == {"format": 2} and (sample.root / "a/instance.yaml").is_file()
    result = sample.ok("connect", extension="sample", folder="a", name="b")
    assert result["reconnected"] is True and result["address"] == "b" and result["initialize_from"] == "b"
    assert "# ours" in sample.read("a/instance.yaml")
    assert sample.read("a/map.yaml") == "format: 1\nfolders: {}\nfiles: {}\n"


def test_changed_addresses_of_nested_instances_are_reported(sample):
    sample.ok("connect", extension="sample", folder="robotics/arm")
    assert sample.ok("connect", extension="sample", folder="robotics")["addresses_changed"] == {"arm": "robotics.arm"}
    assert sample.ok("disconnect", address="robotics")["addresses_changed"] == {"robotics.arm": "arm"}


def test_refused_connections_leave_no_trace(sample, make_extension):
    sample.ok("connect", extension="sample", folder="a")
    before = sample.read("flowkit.yaml")
    sample.fails("connect", "already_connected", extension="sample", folder="a/")
    sample.fails("connect", "invalid_project", extension="sample", folder="deep/a")
    sample.fails("connect", "invalid_location", extension="sample", folder="a/state/inner")
    sample.fails("connect", "extension_not_installed", extension="other", folder="b")
    sample.fails("connect", "extension_not_installed", extension="other@1.0.0", folder="b")
    sample.fails("connect", "invalid_path", extension="sample", folder="../b")
    sample.fails("connect", "invalid_name", extension="sample", folder="my notes")
    sample.fails("connect", "invalid_name", extension="sample", folder="b", name="x.y")
    sample.ok("install", source=str(make_extension(version="2.0.0")))
    sample.fails("connect", "extension_mismatch", extension="sample@2.0.0", folder="b")
    assert sample.read("flowkit.yaml") == before
    assert not any((sample.root / name).exists() for name in ("b", "deep", "my notes", "a/state/inner"))


def test_folder_of_another_extension_is_refused(sample):
    sample.ok("connect", extension="sample", folder="a")
    sample.ok("disconnect", address="a")
    sample.fails("connect", "extension_mismatch", extension="core", folder="a")
    assert sample.ok("connect", extension="core", folder="notes")["extension"] == "core@1.0.0"


def test_newest_installed_version_is_chosen_once(sample, make_extension):
    sample.ok("install", source=str(make_extension(version="1.10.0")))
    assert sample.ok("connect", extension="sample", folder="a")["extension"] == "sample@1.10.0"
    sample.ok("install", source=str(make_extension(version="2.0.0")))
    assert sample.ok("connect", extension="sample", folder="b")["extension"] == "sample@1.10.0"


def test_notices_about_code_facts_and_initialize(project, make_extension):
    contract = "required: [code]\nsystem: {code: instance.project.code}\n"
    skills = {"initialize": {"description": "Start", "instructions": "method", "inputs": "contracts/init.yaml"}}
    project.ok("install", source=str(make_extension(skills=skills, files={"contracts/init.yaml": contract})))
    project.ok("unapprove", extension="sample")
    result = project.ok("connect", extension="sample", folder="a")
    assert result["initialize"] == "a.initialize" and "initialize_from" not in result
    assert {item["code"] for item in result["notices"]} == {"code_not_approved", "missing_fact"}
    # An instance that switched the skill off gets that of Core.
    project.ok("disconnect", address="a")
    project.write("a/instance.yaml", "format: 1\nextension: sample\nskills: {initialize: false}\n")
    assert project.ok("connect", extension="sample", folder="a")["initialize"] == "ext:core.initialize"


def test_the_offered_skill_opens_with_the_given_fields(sample):
    done = sample.ok("connect", extension="sample", folder="a")
    opened = sample.call("open", address=done["initialize"], **{"from": done["initialize_from"]})
    assert opened["ok"] and "caller: a" in opened["text"]


def test_the_extension_leaves_with_its_last_user(sample, make_extension):
    skills = {"do": {"description": "x", "instructions": "method", "use": {"check": {"target": "ext:sample.check"}}}}
    sample.ok("install", source=str(make_extension("router", id="router", skills=skills, operations=None)))
    for extension, folder in (("sample", "a"), ("sample", "b"), ("router", "c")):
        sample.ok("connect", extension=extension, folder=folder)
    assert "extension_removed" not in sample.ok("disconnect", address="a")
    # A route of another extension needs the declaration as well.
    assert "extension_removed" not in sample.ok("disconnect", address="b")
    sample.write("c/instance.yaml", "broken: [")
    assert "extension_removed" not in sample.ok("disconnect", address="c")
    assert set(sample.yaml("flowkit.yaml")["extensions"]) == {"sample", "router"}
    sample.ok("connect", extension="sample", folder="a")
    sample.write("a/instance.yaml", "format: 1\nextension: sample\nrules: {file: none.md}\n")
    assert sample.reason("a") == "missing_file"
    assert sample.ok("disconnect", address="a")["extension_removed"] == "sample"
    assert set(sample.yaml("flowkit.yaml")["extensions"]) == {"router"}


def test_working_folder_inside_the_project(project, make_extension):
    folder = make_extension("project/tools/sample")
    result = project.ok("connect", extension="./tools/sample", folder="a")
    assert result["working"] is True
    assert result["notices"][0]["code"] == "code_not_approved"
    assert project.yaml("flowkit.yaml")["extensions"] == {"sample": {"path": "tools/sample"}}
    (folder / "extension.yaml").write_text((folder / "extension.yaml").read_text().replace("1.0.0", "1.0.1", 1))
    node = project.status()["instances"][0]
    assert (node["extension"], node["working"]) == ("sample@1.0.1", True)
    (folder / "extension.yaml").write_text("format: 2\n")
    assert project.reason("a") == "invalid_fields"


def test_working_folder_outside_the_project_is_approved_once(project, make_extension):
    folder = make_extension()
    project.fails("connect", "path_not_approved", extension="../sample-src", folder="a")
    project.ok("approve", path=str(folder))
    result = project.ok("connect", extension="../sample-src", folder="a")
    assert "notices" not in result
    (folder / "scripts/record.py").write_text("print('new')\n")
    assert project.status()["extensions"] == [{"id": "sample", "working": True, "path": "../sample-src",
                                               "version": "1.0.0", "code_approved": True}]
    project.ok("unapprove", path=str(folder))
    assert project.reason("a") == "path_not_approved"


def test_comments_in_the_project_file_survive(sample):
    sample.write("flowkit.yaml", "# mine\nformat: 2\ninstances: # list\n  - a  # first\n"
                                 "extensions:\n  sample: {version: 1.0.0}  # pinned\n")
    sample.write("a/instance.yaml", "format: 1\nextension: sample\n")
    sample.ok("connect", extension="sample", folder="b")
    assert sample.read("flowkit.yaml") == (
        "# mine\nformat: 2\ninstances: # list\n  - a  # first\n  - b\n"
        "extensions:\n  sample: {version: 1.0.0}  # pinned\n")
    sample.ok("disconnect", address="b")
    assert "- a  # first" in sample.read("flowkit.yaml") and "# mine" in sample.read("flowkit.yaml")


def test_disconnect_a_broken_instance(sample):
    sample.ok("connect", extension="sample", folder="a")
    sample.write("a/instance.yaml", "broken: [")
    assert sample.reason("a") == "invalid_yaml"
    sample.ok("disconnect", address="a")
    sample.fails("disconnect", "unknown_instance", address="a")


@pytest.mark.parametrize("order", [("b.md", "a.md"), ("a.md", "b.md")])
def test_map_is_canonical(order):
    entry = {"digest": "sha256:0", "edition": 1, "links": {}, "type": "note", "id": "x"}
    text = render_map({"files": {name: entry for name in order}, "folders": {}, "ignore": ["build/**"]})
    assert text == ("format: 1\nignore:\n- build/**\nfolders: {}\nfiles:\n"
                    "  a.md:\n    id: x\n    type: note\n    edition: 1\n    digest: sha256:0\n"
                    "  b.md:\n    id: x\n    type: note\n    edition: 1\n    digest: sha256:0\n")


def codes(result):
    return {item["code"] for item in result.get("notices", ())}


def test_files_of_flowkit_and_git_are_no_content(tmp_path):
    root = tmp_path / "work"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)

    def run(command, **args):
        result = api.dispatch(command, args, session="s1", human=True, root=root)
        assert result["ok"], result
        return result
    run("init", agents_file=True)
    (root / ".gitignore").write_text(".flowkit/\nbuild/\n*.log\n")
    for name in ("build/out.bin", "run.log"):
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_text("x")
    (root / "empty/inner").mkdir(parents=True)
    run("connect", extension="core", folder="group/part")
    (root / "group/part/n.md").write_text("Of the inner instance\n")
    assert "existing_content" not in codes(run("connect", extension="core", folder="."))
    run("disconnect", address="core")
    (root / "instance.yaml").unlink()
    (root / "AGENTS.md").write_text("Our own rules\n")
    assert "existing_content" in codes(run("connect", extension="core", folder="."))


def test_a_folder_named_by_a_relative_path_is_recorded_relative_to_the_project(project, make_extension, monkeypatch,
                                                                               user):
    folder = make_extension()
    monkeypatch.chdir(project.root)
    project.ok("install", source=os.path.relpath(folder, project.root))
    project.ok("connect", extension="sample", folder="a")
    source = project.yaml("flowkit.yaml")["extensions"]["sample"]["source"]
    assert source == os.path.relpath(folder, project.root) and "source_hint" not in project.status()
    # Another machine has the project and the extension next to it, in another place.
    elsewhere = project.root.parent / "other machine"
    elsewhere.mkdir()
    shutil.move(folder, elsewhere / folder.relative_to(project.root.parent))
    shutil.move(project.root, elsewhere / project.root.name)
    user.extensions.rename(user.extensions.with_name("old store"))
    root = elsewhere / project.root.name
    monkeypatch.chdir(elsewhere)
    api.dispatch("allow", {}, human=True, root=root)
    done = api.dispatch("sync", {}, human=True, root=root)
    assert done["ok"] and done["extensions"][0]["status"] == "installed"


def test_a_source_that_exists_on_one_machine_only_is_named(sample, user):
    sample.ok("connect", extension="sample", folder="a")
    source = sample.yaml("flowkit.yaml")["extensions"]["sample"]["source"]
    assert os.path.isabs(source)
    status = sample.status()
    assert f"sample ({source})" in status["source_hint"] and status["extensions"][0]["portable"] is False
    assert f"sample ({source})" in sample.ok("sync")["source_hint"]
    user.extensions.rename(user.extensions.with_name("old store"))
    shutil.move(source, source + "-gone")
    assert f"sample ({source})" in sample.fails("sync", "sync_failed")["message"]


def test_a_folder_inside_the_project_and_other_sources_are_portable(project, make_extension, user):
    folder = make_extension()
    inside = project.root / "extensions/sample"
    shutil.copytree(folder, inside)
    project.ok("install", source=str(inside))
    project.ok("connect", extension="sample", folder="a")
    project.ok("install", source="bundled:authoring")
    project.ok("connect", extension="authoring", folder="b")
    sources = {key: node["source"] for key, node in project.yaml("flowkit.yaml")["extensions"].items()}
    assert sources == {"sample": "extensions/sample", "authoring": "bundled"}
    assert "source_hint" not in project.status() and "source_hint" not in project.ok("sync")


def test_a_later_relative_path_to_the_same_folder_counts(project, make_extension, monkeypatch, user):
    folder = make_extension()
    project.ok("install", source=str(folder))
    monkeypatch.chdir(folder.parent)
    assert project.ok("install", source=folder.name)["status"] == "unchanged"
    project.ok("connect", extension="sample", folder="a")
    assert "source_hint" not in project.status()
