"""Create and version working extensions without executing, installing or connecting them."""

import shlex
import shutil

import pytest

from flowkit.kernel import api
from flowkit.kernel.extensions.authoring import next_version
from flowkit.kernel.extensions.store import ExtensionStore


def test_new_extension_is_ready_without_installing_authoring(project):
    before = project.read("flowkit.yaml")
    args = {"id": "true", "description": 'Тест: "кавычки"\n# ещё строка', "human": False}
    preview = project.ok("new-extension", **args, check=True)
    assert not (project.root / "extensions").exists()
    created = project.ok("new-extension", **args)
    assert preview == {"ok": True, "extension": "true@0.1.0", "folder": "extensions/true", "valid": True,
                       "changed": False}
    assert created["valid"] and created["changed"] and created["extension"] == "true@0.1.0"
    assert created["folder"] == "extensions/true"
    folder = project.root / created["folder"]
    assert project.read("extensions/true/instructions/main.md") == (
        api.BUNDLED / "authoring/template/instructions/main.md").read_text()
    valid = project.ok("validate", folder=str(folder))
    assert valid["description"] == args["description"] and valid["skills"] == ["main"]
    assert project.ok("extensions")["installed"] == []
    assert project.read("flowkit.yaml") == before
    assert project.ok("connect", extension="./extensions/true", folder="work", human=False)["working"]


def test_creation_checks_names_folders_and_approval(project):
    project.fails("new-extension", "invalid_name", id="a/b", description="Method")
    project.fails("new-extension", "reserved_id", id="core", description="Method")
    assert not (project.root / "extensions").exists()
    folder = "other/it's mine"
    args = {"id": "mine", "description": "Method", "folder": folder}
    created = project.ok("new-extension", **args)
    for command in ("validate", "install"):
        assert shlex.split(created["next"][command]) == ["flowkit", command, "./" + folder]
    project.fails("new-extension", "already_exists", **args, check=True)
    project.ok("approve", path=str(project.root / folder))
    project.fails("new-extension", "invalid_path", id="inner", description="Method", folder=folder + "/inner")
    project.ok("revoke")
    project.fails("new-extension", "project_not_approved", **args)
    project.fails("extension-version", "project_not_approved", folder=folder, bump="minor", check=True)


@pytest.mark.parametrize("folder", [".", "../unsafe", ".secrets/a", "a/.git/b", ".flowkit/a", "link/a"])
def test_authoring_stays_inside_the_project(project, tmp_path, folder):
    (project.root / "link").symlink_to(tmp_path, target_is_directory=True)
    project.fails("new-extension", "invalid_path", id="mine", description="Method", folder=folder)
    project.fails("extension-version", "invalid_path", folder=folder, bump="major")
    assert not (tmp_path / "a").exists()


@pytest.mark.parametrize(("bump", "expected"), [("major", "2.0.0"), ("minor", "1.10.0"), ("patch", "1.9.4")])
def test_bump_resets_smaller_parts(bump, expected):
    assert next_version("1.9.3", None, bump) == expected


def test_version_keeps_comments_and_only_changes_the_manifest(project, make_extension):
    marker = project.root / "ran"
    folder = project.root / "draft"
    shutil.copytree(make_extension(files={"scripts/record.py": f"open({str(marker)!r},'w')"}), folder)
    manifest = folder / "extension.yaml"
    original = manifest.read_text().replace("version: 1.0.0", "version: '1.0.0'  # release")
    manifest.write_text(original)
    project.ok("approve", path=str(folder))
    before = project.read("flowkit.yaml")
    args = {"folder": "draft", "to": "1.10.2", "human": False}
    preview = project.ok("extension-version", **args, check=True)
    assert manifest.read_text() == original
    updated = project.ok("extension-version", **args)
    assert not preview["changed"] and "next" not in preview
    assert preview["extension"] == updated["extension"] and updated["changed"]
    assert updated["from"] == "sample@1.0.0" and updated["extension"] == "sample@1.10.2"
    assert manifest.read_text() == original.replace("'1.0.0'", "'1.10.2'")
    assert project.read("flowkit.yaml") == before and not marker.exists()
    assert project.ok("extensions")["installed"] == []


@pytest.mark.parametrize(("args", "code"), [
    ({}, "invalid_request"), ({"to": "1.0.0", "bump": "patch"}, "invalid_request"),
    ({"to": "0.1.0"}, "invalid_version"), ({"to": "0.0.9"}, "invalid_version"),
    ({"to": "01.2.3"}, "invalid_version"), ({"bump": "other"}, "schema_validation"),
])
def test_invalid_release_leaves_the_manifest_untouched(project, args, code):
    project.ok("new-extension", id="a", description="A")
    path = "extensions/a/extension.yaml"
    original = project.read(path)
    project.fails("extension-version", code, folder="extensions/a", **args)
    assert project.read(path) == original


def test_installed_version_is_reserved(project, make_extension):
    project.ok("install", source=str(make_extension(version="0.1.0")))
    project.fails("new-extension", "version_conflict", id="sample", description="A")
    assert not (project.root / "extensions").exists()
    project.ok("install", source=str(make_extension("newer", version="0.1.1")))
    project.ok("copy-extension", extension="sample@0.1.0", folder="draft")
    original = project.read("draft/extension.yaml")
    project.fails("extension-version", "version_conflict", folder="draft", bump="patch")
    assert project.read("draft/extension.yaml") == original
    assert project.ok("extension-version", folder="draft", bump="minor")["extension"] == "sample@0.2.0"


def test_invalid_payload_cannot_be_released(project):
    folder = project.ok("new-extension", id="a", description="A")["folder"]
    original = project.read(folder + "/extension.yaml")
    instruction = project.root / folder / "instructions/main.md"
    instruction.unlink()
    project.fails("extension-version", "missing_file", folder=folder, bump="major")
    instruction.symlink_to(project.root / "flowkit.yaml")
    project.fails("extension-version", "invalid_path", folder=folder, bump="major")
    assert project.read(folder + "/extension.yaml") == original


def test_creation_never_replaces_an_existing_release_or_an_empty_folder(project):
    project.ok("new-extension", id="mine", description="A")
    project.ok("extension-version", folder="extensions/mine", to="1.2.3")
    original = project.read("extensions/mine/extension.yaml")
    (project.root / "empty").mkdir()
    for folder in ("extensions/mine", "empty"):
        for preview in (True, False):
            project.fails("new-extension", "already_exists", id="other", folder=folder, description="B",
                          check=preview, human=False)
    assert project.read("extensions/mine/extension.yaml") == original
    assert not list((project.root / "empty").iterdir())


def test_release_only_updates_an_unlinked_manifest(project):
    folder = project.ok("new-extension", id="mine", description="A")["folder"]
    path = project.root / folder / "extension.yaml"
    copy = project.root / "second"
    copy.hardlink_to(path)
    for check in (True, False):
        project.fails("extension-version", "invalid_path", folder=folder, bump="major", check=check)
    assert path.samefile(copy)


def test_release_does_not_overwrite_an_edit_during_validation(project, monkeypatch):
    folder = project.ok("new-extension", id="mine", description="A")["folder"]
    path = project.root / folder / "extension.yaml"
    edited = path.read_text().replace("description: A", "description: Edited")
    read_folder = ExtensionStore.load_folder

    def change_during_validation(store, stage):
        path.write_text(edited)
        return read_folder(store, stage)

    monkeypatch.setattr(ExtensionStore, "load_folder", change_during_validation)
    project.fails("extension-version", "edit_failed", folder=folder, bump="major")
    assert path.read_text() == edited
