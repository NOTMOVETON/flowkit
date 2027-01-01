import shlex
import shutil
import subprocess

import pytest

from flowkit.kernel import api
from flowkit.kernel.extensions.sources import Sources
from flowkit.kernel.secrets.stores import SecretFile


def test_init_creates_and_approves(tmp_path):
    root = tmp_path / "new/project"
    result = api.dispatch("init", {"description": "My wiki"}, human=True, root=root)
    line = result.pop("agents_line")
    assert line["files"] == ["AGENTS.md"] and "`flowkit open`" in line["line"] and not (root / "AGENTS.md").exists()
    assert result == {"ok": True, "root": str(root), "approved": True, "gitignore_updated": False}
    assert (root / "flowkit.yaml").read_text() == "format: 2\ndescription: My wiki\n"
    assert api.dispatch("status", {}, root=root)["description"] == "My wiki"
    asked = []
    again = api.dispatch("init", {}, human=True, root=root, confirm=lambda text: asked.append(text) or True)
    assert again["error"]["code"] == "already_initialized" and asked == []


def test_init_ignores_the_cache_in_a_repository(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (root / ".gitignore").write_text("build")
    assert api.dispatch("init", {}, human=True, root=root)["gitignore_updated"] is True
    assert (root / ".gitignore").read_text() == "build\n.flowkit/\n"
    (root / "flowkit.yaml").unlink()
    assert api.dispatch("init", {}, human=True, root=root)["gitignore_updated"] is False


def test_unapproved_project_gives_no_content(sample):
    sample.write("flowkit.yaml", "format: 2\ndescription: Secret plans\n")
    assert sample.ok("revoke")["changed"] is True
    status = sample.ok("status", human=False)
    assert status["approved"] is False and "Secret" not in str(status)
    assert "project" not in sample.ok("extensions", human=False)
    for command, args in (("connect", {"extension": "sample", "folder": "a"}), ("disconnect", {"address": "a"}),
                          ("settings", {"address": "a"})):
        sample.fails(command, "project_not_approved", human=False, **args)
    shown = sample.ok("allow")
    assert shown["description"] == "Secret plans"
    assert sample.ok("status")["approved"] is True


def test_status_of_a_working_project(sample):
    sample.ok("connect", extension="sample", folder="a")
    status = sample.status()
    assert status["core"] == "core@1.0.0" and status["broken"] == []
    assert status["instances"] == [{"address": "a", "path": "a", "extension": "sample@1.0.0",
                                    "description": "A sample method"}]
    assert status["extensions"][0]["code_approved"] is True


def test_status_names_damaged_maps_and_state_files(sample):
    for folder in ("a", "b"):
        sample.ok("connect", extension="sample", folder=folder)
    assert "damaged" not in sample.status()
    for name, text in (("map.yaml", "format: 1\nfiles: ["), ("state/works.yaml", "format: 9\n"),
                       ("archive/works.yaml", "format: 1\nworks: {x: {title: 5}}\n")):
        sample.write(f"a/{name}", text)
    status = sample.status()
    assert status["broken"] == [] and set(sample.addresses().values()) == {"a", "b"}
    assert [(item["address"], item["code"]) for item in status["damaged"]] == [
        ("a", "invalid_yaml"), ("a", "invalid_value"), ("a", "invalid_fields")]
    for item, file in zip(status["damaged"], ("map.yaml", "state/works.yaml", "archive/works.yaml")):
        assert f"a/{file}: " in item["message"]
    # A wrapper that only asks whether the project is approved does not pay for this.
    assert "damaged" not in api.dispatch("status", {}, root=sample.root)


def test_status_warns_of_instructions_that_stop_every_open(sample):
    sample.ok("connect", extension="sample", folder="a")
    text = sample.read("flowkit.yaml")
    sample.write("flowkit.yaml", text + "instructions: {file: rules.md}\n")
    [warning] = sample.status()["warnings"]
    assert warning["code"] == sample.fails("open", "missing_file", address="a")["code"]
    assert "rules.md" in warning["message"]
    sample.write("rules.md", "Be kind.\n")
    assert "warnings" not in sample.status() and "Be kind." in sample.ok("open", address="a")["text"]


def test_sync_restores_from_the_recorded_source(sample, tmp_path):
    shutil.move(tmp_path / "sample-src", sample.root / "ext")
    sample.write("flowkit.yaml", "format: 2\nextensions:\n  sample: {version: 1.0.0, source: ext}\n"
                                 "instances: [a]\n")
    sample.write("a/instance.yaml", "format: 1\nextension: sample\n")
    assert sample.ok("sync")["extensions"][0]["status"] == "present"
    sample.ok("uninstall", extension="sample")
    assert sample.reason("a") == "extension_not_installed"
    assert sample.ok("sync")["extensions"] == [
        {"id": "sample", "status": "installed", "version": "1.0.0", "code_approved": False}]
    assert sample.addresses() == {"a": "a"}


def test_sync_reports_every_failure(sample, make_extension):
    folder = make_extension("project/ext", version="3.0.0")
    sample.write("flowkit.yaml", "format: 2\nextensions:\n  sample: {version: 1.0.0}\n"
                                 "  nowhere: {version: 1.0.0}\n  wrong: {version: 1.0.0, source: ext}\n"
                                 "  work: {path: ext}\n")
    results = sample.fails("sync", "sync_failed")["details"]["extensions"]
    assert {item["id"]: item.get("problem", {}).get("code") for item in results} == {
        "sample": None, "nowhere": "extension_not_installed", "wrong": "source_mismatch",
        "work": "extension_mismatch"}
    assert folder.is_dir()


def test_allow_path_approves_what_a_path_really_leads_to(project, tmp_path):
    project.fails("allow-path", "missing_file", path=str(tmp_path / "none"))
    (tmp_path / "link").symlink_to(tmp_path / "elsewhere")
    assert project.ok("allow-path", path=str(tmp_path / "link"))["path"] == str(tmp_path / "elsewhere")
    assert project.ok("revoke-path", path=str(tmp_path / "elsewhere"))["changed"] is True
    assert project.ok("revoke-path", path=str(tmp_path / "elsewhere"))["changed"] is False


def git(root, *arguments):
    return subprocess.run(["git", "-C", str(root), *arguments], check=True, capture_output=True, text=True).stdout


def test_init_sets_git_up_and_a_clone_is_told(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    result = api.dispatch("init", {}, human=True, root=root)
    assert result["git"]["merge_driver"].startswith("set -- %O %A %B %P; o=$(flowkit merge-file")
    assert git(root, "config", "--local", "merge.flowkit.driver").startswith("set -- %O %A %B %P; o=$(flowkit merge-file")
    assert api.dispatch("connect", {"extension": "core", "folder": "notes"}, root=root)["ok"]
    assert "/notes/map.yaml merge=flowkit" in (root / ".gitattributes").read_text()
    assert "git_hint" not in api.dispatch("status", {}, root=root)
    assert "setup-git" not in api.dispatch("open", {}, session="s", root=root)["text"]
    git(root, "config", "--local", "--unset", "merge.flowkit.driver")  # as after a clone
    assert "flowkit setup-git" in api.dispatch("status", {}, root=root)["git_hint"]
    assert "Run: flowkit setup-git" in api.dispatch("open", {}, session="s2", root=root)["text"]
    assert api.dispatch("setup-git", {}, root=root)["ok"]
    assert "git_hint" not in api.dispatch("status", {}, root=root)
    assert api.dispatch("disconnect", {"address": "notes"}, root=root)["ok"]
    assert "notes" not in (root / ".gitattributes").read_text()


def test_a_project_without_the_list_of_flowkit_keeps_its_attributes(project):
    git(project.root, "init", "-q")
    project.ok("connect", extension="core", folder="notes")
    assert not (project.root / ".gitattributes").exists()


def test_init_adds_the_line_for_agents_when_asked(tmp_path):
    root = tmp_path / "p"
    root.mkdir()
    (root / "CLAUDE.md").write_text("Be kind.")
    assert api.dispatch("init", {"agents_file": True}, human=True, root=root)["agents_files_updated"] == [
        "AGENTS.md", "CLAUDE.md"]
    assert (root / "CLAUDE.md").read_text().startswith("Be kind.\n\nThis project is managed with FlowKit")
    assert "agents_hint" not in api.dispatch("status", {}, root=root)
    (root / "flowkit.yaml").unlink()
    assert api.dispatch("init", {"agents_file": True}, human=True, root=root)["agents_files_updated"] == []
    (root / "AGENTS.md").unlink()
    (root / "CLAUDE.md").write_text("See @AGENTS.md")
    assert "AGENTS.md" in api.dispatch("status", {}, root=root)["agents_hint"]
    (root / "flowkit.yaml").unlink()
    assert api.dispatch("init", {}, human=True, root=root)["agents_line"]["files"] == ["AGENTS.md"]


def test_descriptions_of_core_instances(project):
    project.ok("connect", extension="core", folder=".", name="all")
    project.write("ideas/one.md", "One\n")
    project.ok("describe", instance="all", note="ideas", about="Raw ideas")
    for folder in ("ideas", "other"):
        project.ok("connect", extension="core", folder=folder)
    project.ok("connect", extension="core", folder="plans", description="What comes next")

    def described():
        return {item["address"]: item["description"] for item in project.status()["instances"]}
    assert described() == {"all": "Notes in the project folder", "ideas": "Raw ideas", "other": "Notes in other",
                           "plans": "What comes next"}
    text = project.ok("open")["text"]
    assert "— Raw ideas" in text and "— What comes next" in text and "Standard texts and definitions" not in text
    project.ok("disconnect", address="plans")
    project.write("plans/instance.yaml", "# Mine\n" + project.read("plans/instance.yaml"))
    project.ok("connect", extension="core", folder="plans", description="Later")
    assert described()["plans"] == "Later" and project.read("plans/instance.yaml").startswith("# Mine")


def test_missing_extensions_name_the_command(project, make_extension):
    available = project.ok("extensions")["available"]
    assert [item["install"] for item in available] == ["flowkit install bundled:authoring"]
    error = project.fails("connect", "extension_not_installed", extension="authoring", folder="x")
    assert "flowkit install bundled:authoring" in error["message"]
    assert "flowkit install <source>" in project.fails("connect", "extension_not_installed", extension="other",
                                                       folder="x")["message"]
    project.ok("install", source="bundled:authoring")
    assert "available" not in project.ok("extensions")
    project.ok("install", source=str(make_extension()))
    project.ok("connect", extension="sample", folder="a")
    project.ok("uninstall", extension="sample")
    [broken] = project.status()["broken"]
    assert "flowkit sync" in broken["reason"]["message"]


def test_a_moved_instance_folder_is_recognized(project, make_extension):
    project.ok("install", source=str(make_extension()))
    project.ok("connect", extension="core", folder=".", name="all")
    project.ok("connect", extension="sample", folder="area/a")
    (project.root / "moved").mkdir()
    project.ok("describe", instance="all", note="moved", about="New home")
    (project.root / "area/a").rename(project.root / "moved/b")
    [broken] = project.status()["broken"]
    command = ("flowkit disconnect a && flowkit connect sample@1.0.0 moved/b --name a")
    assert broken["reason"]["message"].endswith(f"It may be moved/b now, but this is only a guess; then run: {command}")
    assert command in project.ok("open")["text"]
    assert "new" not in project.ok("check", instance="all")["instances"][0]
    project.fails("register", "ignored_path", instance="all", paths=["moved/b/instance.yaml"])
    project.ok("disconnect", address="a")
    project.ok("connect", extension="sample@1.0.0", folder="moved/b", name="a")
    assert project.status()["broken"] == []
    project.ok("disconnect", address="a")
    project.ok("connect", extension="sample", folder="gone")
    for path in (project.root / "gone").rglob("*"):
        path.unlink() if path.is_file() else None
    (project.root / "moved/b/instance.yaml").unlink()
    [broken] = project.status()["broken"]
    assert "deleted or moved" in broken["reason"]["message"] and "flowkit disconnect gone" in broken["reason"]["message"]


def lost(project, address):
    """Return the reason why an instance is broken, with its details."""
    return project.fails("open", "broken_instance", address=address)["details"]["reason"]


def test_a_lost_folder_is_not_taken_for_one_of_another_extension(project, make_extension):
    """An extension that only the lost instance can have had tells it from other folders."""
    project.ok("install", source=str(make_extension()))
    project.ok("connect", extension="core", folder="ideas")
    project.ok("connect", extension="core", folder="old")
    project.ok("disconnect", address="old")
    project.ok("connect", extension="sample", folder="a")
    (project.root / "a").rename(project.root / "b")
    assert lost(project, "a")["details"]["moved_to"] == ["b"]
    project.write("copies/a/instance.yaml", "format: 1\nextension: sample\n")
    found = lost(project, "a")
    assert found["details"]["moved_to"] == ["copies/a"] and "has the same name" in found["message"]


def test_the_instance_of_the_project_folder_has_not_moved(sample):
    sample.ok("connect", extension="sample", folder=".")
    sample.write("copy/instance.yaml", "format: 1\nextension: sample\n")
    (sample.root / "instance.yaml").unlink()
    [broken] = sample.status()["broken"]
    assert broken["reason"]["message"].endswith("Restore it, or remove the instance with: flowkit disconnect .")
    assert sample.ok("disconnect", address=broken["address"])["path"] == "."


@pytest.mark.parametrize("source", ["installed", "working"])
def test_the_commands_for_a_moved_folder_work_as_they_are(project, make_extension, source):
    if source == "installed":
        project.ok("install", source=str(make_extension()))
    else:
        shutil.move(make_extension(), project.root / "my method")
    reference = "sample" if source == "installed" else "./my method"
    project.ok("connect", extension=reference, folder="a", name="bench")
    (project.root / "a").rename(project.root / "moved to")
    [command] = lost(project, "bench")["details"]["commands"]
    for line in command.split(" && "):
        words = shlex.split(line)
        names = {"disconnect": ["address"], "connect": ["extension", "folder", "--name", "name"]}[words[1]]
        project.ok(words[1], **{name: word for name, word in zip(names, words[2:]) if name != word})
    assert project.addresses() == {"moved to": "bench"} and project.status()["broken"] == []


def test_setup_checks_and_prepares_an_existing_git_project(project, make_extension, flowkit_home, monkeypatch):
    root = project.root
    make_extension("project/ext", secrets={"key": {"description": "A key", "as": "value", "required": True}},
                   operations={"record": {"description": "Save a source", "inputs": "contracts/record.yaml",
                                          "outputs": "contracts/record.yaml", "handler": "scripts/record.py",
                                          "secrets": ["key"]}},
                   files={"scripts/record.py": "raise RuntimeError('Do not run during setup')\n"})
    project.write("flowkit.yaml", "format: 2\nextensions:\n  sample: {version: 1.0.0, source: ext}\ninstances: [a]\n")
    project.write("a/instance.yaml", "format: 1\nextension: sample\n")
    project.write(".secrets/key", "only visible to approved code\n")
    git(root, "init", "-q")
    project.ok("revoke")

    def no_secret_value(*args):
        pytest.fail("Setup read a secret value")

    monkeypatch.setattr(SecretFile, "value", no_secret_value)

    def snapshot():
        return {file: file.read_bytes() for folder in (root, flowkit_home) for file in folder.rglob("*") if file.is_file()}

    before = snapshot()
    asked = []
    planned = api.dispatch("setup", {"check": True}, human=True, root=root, session="s",
                           confirm=lambda text: asked.append(text) or True)
    assert planned["ok"] and planned["allow"] == "needed"
    assert planned["extensions"] == [{"id": "sample", "version": "1.0.0", "source": "ext",
                                      "status": "needed", "command": "flowkit sync"}]
    assert planned["git"] == {"status": "needed", "command": "flowkit setup-git"}
    assert not asked and snapshot() == before
    assert project.fails("setup", "human_required", human=False, check=True)["details"]["command"] == "setup"

    refused = api.dispatch("setup", {}, human=True, root=root, confirm=lambda text: False)
    assert refused["error"]["code"] == "not_confirmed" and snapshot() == before
    result = api.dispatch("setup", {}, human=True, root=root, confirm=lambda text: asked.append(text) or True)
    assert result["ok"] and result["allow"] == "approved" and len(asked) == 1
    assert "let agents read the texts" in asked[0] and "sample@1.0.0 from ext" in asked[0]
    assert result["extensions"] == [{"id": "sample", "version": "1.0.0", "status": "installed",
                                      "code_approved": False, "command": "flowkit approve sample@1.0.0"}]
    assert result["git"] == {"status": "configured"}
    assert result["secrets"][0]["command"] == "flowkit allow-secret a key"
    assert "only visible to approved code" not in str(result)
    assert "/a/map.yaml merge=flowkit" in project.read(".gitattributes")
    assert ".flowkit/" in project.read(".gitignore")
    assert not (root / ".flowkit/store.sqlite3").exists()

    before = snapshot()
    repeated = api.dispatch("setup", {}, human=True, root=root, confirm=lambda text: pytest.fail(text))
    assert repeated["ok"] and repeated["allow"] == "allowed"
    assert repeated["extensions"][0]["status"] == "present" and repeated["git"] == {"status": "ready"}
    assert snapshot() == before


def test_setup_reports_a_partial_result_and_retries_only_missing_steps(project, make_extension):
    make_extension("project/ext")
    project.ok("revoke")
    project.write("flowkit.yaml", "format: 2\nextensions:\n  sample: {version: 1.0.0, source: ext}\n"
                                 "  other: {version: 1.0.0, source: ext}\n")
    git(project.root, "init", "-q")
    partial = project.fails("setup", "setup_failed")["details"]
    assert partial["allow"] == "approved" and partial["git"]["status"] == "configured"
    installed, failed = partial["extensions"]
    assert installed["status"] == "installed" and not installed["code_approved"]
    assert failed["status"] == "failed" and failed["problem"]["code"] == "source_mismatch"
    make_extension("project/other", id="other")
    project.write("flowkit.yaml", project.read("flowkit.yaml").replace("other: {version: 1.0.0, source: ext}",
                                                                    "other: {version: 1.0.0, source: other}"))
    asked = []
    result = api.dispatch("setup", {}, human=True, root=project.root, confirm=lambda text: asked.append(text) or True)
    assert result["ok"] and result["allow"] == "allowed" and result["git"] == {"status": "ready"}
    assert [item["status"] for item in result["extensions"]] == ["present", "installed"]
    assert len(asked) == 1 and "other@1.0.0 from other" in asked[0] and "sample@1.0.0" not in asked[0]


def test_setup_leaves_git_alone_outside_a_repository(project, tmp_path):
    assert project.ok("setup", check=True)["git"] == {"status": "not_a_repository"}
    result = api.dispatch("setup", {}, human=True, root=project.root, confirm=lambda text: pytest.fail(text))
    assert result["ok"] and not (project.root / ".gitattributes").exists()
    missing = api.dispatch("setup", {"check": True}, human=True, root=tmp_path)
    assert missing["error"]["code"] == "project_not_found"


def test_setup_check_leaves_remote_sources_unopened(project, monkeypatch):
    def no_fetch(*args, **kwargs):
        pytest.fail("Setup check fetched an extension source")

    monkeypatch.setattr(Sources, "fetch", no_fetch)
    project.write("flowkit.yaml", "format: 2\nextensions:\n  sample: {version: 1.0.0, "
                                 "source: 'git+https://example.invalid/repository@v1.0.0'}\n")
    result = project.ok("setup", check=True)
    [extension] = result["extensions"]
    assert extension["status"] == "needed" and extension["version"] == "1.0.0"


def test_setup_preserves_restore_when_git_cannot_be_set_up(project, make_extension, tmp_path):
    make_extension("project/ext")
    project.write("flowkit.yaml", "format: 2\nextensions:\n  sample: {version: 1.0.0, source: ext}\n")
    git(project.root, "init", "-q")
    outside = tmp_path / "outside"
    outside.write_text("keep this file\n")
    attributes = project.root / ".gitattributes"
    attributes.symlink_to(outside)
    assert project.ok("setup", check=True)["git"]["status"] == "failed"
    result = project.fails("setup", "setup_failed")["details"]
    assert result["git"]["status"] == "failed" and result["git"]["problem"]["code"] == "invalid_path"
    assert result["extensions"][0]["status"] == "installed"
    assert outside.read_text() == "keep this file\n"
    attributes.unlink()
    repaired = project.ok("setup")
    assert repaired["extensions"][0]["status"] == "present" and repaired["git"]["status"] == "configured"
