import shutil
import subprocess

from flowkit.kernel import api


def test_init_creates_and_approves(tmp_path):
    root = tmp_path / "new/project"
    result = api.dispatch("init", {"description": "My wiki"}, human=True, root=root)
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


def test_allow_path_needs_an_existing_plain_folder(project, tmp_path):
    project.fails("allow-path", "missing_file", path=str(tmp_path / "none"))
    (tmp_path / "link").symlink_to(tmp_path / "elsewhere")
    project.fails("allow-path", "invalid_path", path=str(tmp_path / "link"))
    project.ok("allow-path", path=str(tmp_path / "elsewhere"))
    assert project.ok("revoke-path", path=str(tmp_path / "elsewhere"))["changed"] is True
    assert project.ok("revoke-path", path=str(tmp_path / "elsewhere"))["changed"] is False
