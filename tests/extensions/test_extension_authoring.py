"""The extension for authors: installing it, its skills and the folder it starts from."""

from __future__ import annotations

from pathlib import Path
import shutil

import pytest

from extension_support import FOLDERS, Place


def test_it_is_installed_by_a_person(place):
    assert place.fails("install", human=False, source="bundled:authoring") == "human_required"
    result = place.ok("install", source="bundled:authoring")
    assert result["source"] == "bundled" and [item["name"] for item in result["approved_operations"]] == ["start"]


@pytest.mark.parametrize("skill, inputs, expected", [
    ("create", {"practice": "Reviewing drawings"},
     ["practice: Reviewing drawings", "# Turn a practice", "## Cutting a practice", "## Try it out",
      "flowkit new-extension", "operation.start"]),
    ("port", {"source": "skills/review"},
     ["# Port existing instructions", "flowkit new-extension", "mapping:", "## Try it out"]),
    ("fix", {"target": "review", "remarks": ["42"]},
     ["target: review", "42", "# Fix what remarks are about", "feedback.show", "extension-version", "feedback.close"]),
    ("manifest", {}, ["# extension.yaml", "core.write_note", "## Parts an instance may replace"]),
    ("contracts", {}, ["# Contracts", "caller.project.code", "format: reference"]),
    ("operations", {}, ["# State and operations", "core.works", "migrate"]),
    ("testing", {}, ["# Checking an extension", "## Working mode", "flowkit extension-version"]),
])
def test_every_skill_opens(authoring, skill, inputs, expected):
    for address, options in ((f"authoring.{skill}", {}), (f"ext:authoring.{skill}", {"from": "notes"})):
        text = authoring.text(address, inputs=inputs, **options)
        assert [part for part in expected if part not in text] == []


def test_a_new_extension_starts_from_the_template(authoring):
    inputs = {"id": "review", "description": 'Review drawings: "first" look'}
    made = authoring.ok("call", human=False, address="authoring", operation="start", inputs=inputs, request_id="1")
    assert made["created"] and made["folder"] == "extensions/review"
    assert made["files"] == ["extension.yaml", "instructions/main.md"]
    checked = authoring.ok("validate", folder=str(authoring.root / made["folder"]))
    assert checked["extension"] == "review@0.1.0" and checked["description"] == inputs["description"]
    connected = authoring.ok("connect", extension="./extensions/review", folder="trial")
    assert connected["working"]
    assert "# The result of this skill" in authoring.text("trial.main", inputs={"task": "Look"})


def test_starting_overwrites_nothing_and_stays_in_the_project(authoring):
    authoring.write("mine/note.md", "Mine\n")
    for number, folder in enumerate(("mine", ".", "../outside", "/tmp/outside")):
        answer = authoring.ok("call", address="ext:authoring", operation="start", request_id=str(number),
                              inputs={"id": "x", "description": "x", "folder": folder}, **{"from": "notes"})
        assert not answer["created"] and answer["problem"]
    assert [path.name for path in (authoring.root / "mine").iterdir()] == ["note.md"]
    assert not (authoring.root.parent / "outside").exists()


def test_start_accepts_an_empty_folder(authoring: Place) -> None:
    target = authoring.root / "empty"
    target.mkdir()
    target.chmod(0o750)
    made = authoring.ok("call", address="authoring", operation="start", request_id="empty",
                        inputs={"id": "review", "description": "Review drawings", "folder": "./empty"})
    assert made["created"] and made["folder"] == "empty"
    assert (target / "extension.yaml").is_file()
    assert target.stat().st_mode & 0o777 == 0o750


def test_start_refuses_links_private_folders_and_core(authoring: Place) -> None:
    root = authoring.root
    (root / "inside").mkdir()
    (root / "link").symlink_to(root / "inside", target_is_directory=True)
    (root / "dangling").symlink_to(root / "missing", target_is_directory=True)
    for folder in ("link", "link/nested", "dangling", "dangling/nested", ".git/review",
                   ".flowkit/review", ".secrets/review", "inside/.secrets/review"):
        result = authoring.ok("call", address="authoring", operation="start", request_id=folder,
                              inputs={"id": "review", "description": "Review drawings", "folder": folder})
        assert not result["created"] and result["problem"]
    reserved = authoring.ok("call", address="authoring", operation="start", request_id="reserved",
                            inputs={"id": "core", "description": "Review drawings"})
    assert not reserved["created"] and reserved["problem"]
    assert not any((root / "inside").iterdir())
    assert not (root / "missing").exists()
    assert not (root / ".git").exists()
    assert not (root / ".flowkit/review").exists()
    assert not (root / ".secrets").exists()
    assert not (root / "extensions").exists()


def test_start_leaves_no_partial_folder_after_a_copy_failure(place: Place, tmp_path: Path) -> None:
    authoring = tmp_path / "authoring-source"
    shutil.copytree(FOLDERS["authoring"], authoring)
    (authoring / "template/instructions/main.md").write_bytes(b"\xff")
    place.ok("approve", path=str(authoring))
    place.ok("connect", extension=str(authoring), folder="author")
    before = set(place.root.iterdir())
    failed = place.ok("call", address="author", operation="start", request_id="bad-template",
                      inputs={"id": "review", "description": "Review drawings"})
    assert not failed["created"] and failed["problem"]
    assert set(place.root.iterdir()) == before


def test_the_template_is_the_smallest_form():
    names = {path.relative_to(FOLDERS["template"]).as_posix() for path in FOLDERS["template"].rglob("*")
             if path.is_file()}
    assert names == {"extension.yaml", "instructions/main.md"}
