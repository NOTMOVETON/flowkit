"""The extension for authors: installing it, its skills and the folder it starts from."""

from __future__ import annotations

import pytest

from extension_support import FOLDERS


def test_it_is_installed_by_a_person(place):
    assert place.fails("install", human=False, source="bundled:authoring") == "human_required"
    result = place.ok("install", source="bundled:authoring")
    assert result["source"] == "bundled" and [item["name"] for item in result["approved_operations"]] == ["start"]


@pytest.mark.parametrize("skill, inputs, expected", [
    ("create", {"practice": "Reviewing drawings"},
     ["practice: Reviewing drawings", "# Turn a practice", "## Cutting a practice", "## Try it out", "operation.start"]),
    ("port", {"source": "skills/review"}, ["# Port existing instructions", "mapping:", "## Try it out"]),
    ("fix", {"target": "review", "remarks": ["42"]},
     ["target: review", "42", "# Fix what remarks are about", "feedback.show", "feedback.close"]),
    ("manifest", {}, ["# extension.yaml", "core.write_note", "## Parts an instance may replace"]),
    ("contracts", {}, ["# Contracts", "caller.project.code", "format: reference"]),
    ("operations", {}, ["# State and operations", "core.works", "migrate"]),
    ("testing", {}, ["# Checking an extension", "## Working mode"]),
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


def test_the_template_is_the_smallest_form():
    names = {path.relative_to(FOLDERS["template"]).as_posix() for path in FOLDERS["template"].rglob("*")
             if path.is_file()}
    assert names == {"extension.yaml", "instructions/main.md"}
