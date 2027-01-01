"""An installed version can become an editable folder with its own approvals."""

from __future__ import annotations

import shutil

import pytest
import yaml

from flowkit.kernel import api
from flowkit.kernel.extensions.store import folder_digest


def test_copy_uses_the_installed_bytes_without_switching_the_project(project, make_extension):
    source = make_extension(feedback="https://example.org/issues")
    (source / ".ignored").write_text("outside the payload")
    installed = project.ok("install", source=str(source))
    project.ok("connect", extension="sample", folder="records")
    before = project.read("flowkit.yaml")
    shutil.rmtree(source)

    copied = project.ok("copy-extension", human=False, extension="sample", folder="extensions/sample")
    target = project.root / "extensions/sample"
    assert copied["extension"] == "sample@1.0.0"
    assert copied["path"] == str(target)
    assert copied["digest"] == folder_digest(target) == installed["digest"]
    assert not (target / ".ignored").exists()
    assert yaml.safe_load((target / ".flowkit-origin.yaml").read_text()) == {
        "format": 1, "extension": "sample@1.0.0", "kind": "folder", "source": str(source),
        "digest": installed["digest"],
    }
    assert project.read("flowkit.yaml") == before
    [instance] = project.status()["instances"]
    assert instance["extension"] == "sample@1.0.0"
    assert "working" not in instance
    assert project.ok("extensions")["installed"][0]["code_approved"] is True

    other = target.parent / "trial"
    assert api.dispatch("init", {}, root=other, human=True)["ok"]
    assert api.dispatch("allow-path", {"path": str(target)}, root=other, human=True)["ok"]
    connected = api.dispatch("connect", {"extension": str(target), "folder": "records"}, root=other, human=True)
    assert connected["ok"] and connected["working"]
    listed = api.dispatch("extensions", {}, root=other, human=True)["project"][0]
    assert {"kind": "working", "path": "../sample", "extension": "sample@1.0.0",
            "feedback": "https://example.org/issues", "code_approved": False}.items() <= listed.items()


def test_copy_refuses_changed_bytes(sample, user):
    (user.extensions / "sample/1.0.0/instructions/order.md").write_text("different bytes")
    sample.fails("copy-extension", "extension_integrity", extension="sample", folder="extensions/sample")
    assert not (sample.root / "extensions").exists()


def test_copy_refuses_an_existing_entry(sample, tmp_path):
    existing = sample.root / "existing"
    existing.mkdir()
    target = tmp_path / "outside-target"
    (sample.root / "link").symlink_to(target)
    for folder in ("existing", "link"):
        sample.fails("copy-extension", "already_exists", extension="sample", folder=folder)
    assert not list(existing.iterdir())
    assert not target.exists()


@pytest.mark.parametrize("folder", [".", "../unsafe", ".secrets/copy", ".git/copy", ".flowkit/copy"])
def test_copy_cannot_leave_project_folders(sample, folder):
    sample.fails("copy-extension", "invalid_path", extension="sample", folder=folder)


def test_copy_cannot_traverse_a_symlink(sample, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (sample.root / "redirect").symlink_to(outside, target_is_directory=True)
    sample.fails("copy-extension", "invalid_path", extension="sample", folder="redirect/nested/sample")
    assert not list(outside.iterdir())


def test_copy_is_disjoint_from_formerly_approved_folders(sample, make_extension):
    former = make_extension("former")
    working = sample.root / "working"
    shutil.move(str(former), working)
    sample.ok("approve", path=str(working))
    sample.fails("copy-extension", "invalid_path", extension="sample", folder="working/inside")
    shutil.rmtree(working)
    sample.fails("copy-extension", "invalid_path", extension="sample", folder="working")
    assert not working.exists()


def test_copy_requires_approval_and_a_version_for_an_ambiguous_id(sample, make_extension):
    sample.ok("install", source=str(make_extension("another", version="1.1.0")))
    sample.fails("copy-extension", "version_required", extension="sample", folder="copy")
    sample.ok("copy-extension", extension="sample@1.1.0", folder="copy")
    sample.ok("revoke")
    sample.fails("copy-extension", "project_not_approved", extension="sample@1.0.0", folder="refused")
    assert not (sample.root / "refused").exists()


def test_only_installed_extensions_can_be_copied(project):
    project.fails("copy-extension", "reserved_id", extension="core", folder="copy")
    project.fails("copy-extension", "extension_not_installed", extension="authoring", folder="copy")
    assert not (project.root / "copy").exists()
