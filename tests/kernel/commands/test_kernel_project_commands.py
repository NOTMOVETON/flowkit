import shutil
import subprocess

from flowkit.kernel import api


def test_init_creates_and_approves(tmp_path):
    root = tmp_path / "new/project"
    result = api.dispatch("init", {"description": "My wiki"}, human=True, root=root)
    line = result.pop("agents_line")
    assert line["files"] == ["AGENTS.md"] and "`flowkit open`" in line["line"] and not (root / "AGENTS.md").exists()
    assert result == {"ok": True, "root": str(root), "approved": True, "gitignore_updated": False}
    assert (root / "flowkit.yaml").read_text() == "format: 2\ndescription: My wiki\n"
    assert api.dispatch("status", {}, root=root)["description"] == "My wiki"
    assert api.dispatch("init", {}, human=True, root=root)["error"]["code"] == "already_initialized"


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
    assert result["git"]["merge_driver"].startswith("flowkit merge-file")
    assert git(root, "config", "--local", "merge.flowkit.driver").startswith("flowkit merge-file")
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
    assert command in broken["reason"]["message"]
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
