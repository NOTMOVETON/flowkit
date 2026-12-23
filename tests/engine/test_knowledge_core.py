"""Verify the bundled Core methods and their contracts in real project context."""

from pathlib import Path

import pytest
import yaml

from flowkit.engine.context import assemble, resolve, validate_inputs, validate_outputs
from flowkit.engine.model import EngineError
from flowkit.engine.packages import validate_package


ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "flowkit/engine/bundled/core-1.0.0"
DEFINITIONS = ROOT / "flowkit/bundled/core-0.4.0/ontology/definitions.yaml"


def test_core_manifest_preserves_exact_definitions():
    package = validate_package(CORE)
    manifest = package.manifest
    previous = yaml.safe_load(DEFINITIONS.read_text(encoding="utf-8"))

    assert package.ref == "core@1.0.0"
    assert manifest["entry"] == "flowkit"
    assert set(manifest["skills"]) == {
        "flowkit", "ontology", "create-note", "update-note", "create-extension",
    }
    for group in ("types", "relations"):
        expected = {
            name: {"description": definition["description"]}
            for name, definition in previous[group].items()
        }
        assert manifest["ontology"][group] == expected


def test_core_entry_and_skill_contract(example_project):
    root = assemble(example_project)
    assert "Working with FlowKit" in root.text
    assert "Choosing and executing a skill" in root.text
    assert "core.note@0.3.9" in root.text
    assert "core.based_on@0.3.0" in root.text
    assert "Reading notes and their relationships" not in root.text
    assert "create-extension" in root.text
    assert "Prepare and save a Markdown note answering one question." in root.text
    assert "Generate a lowercase UUID once" not in root.text
    assert "Create a disposable test project" not in root.text

    brief = assemble(example_project, "core.create-note", mode="brief")
    assert "required: [instance, question]" in brief.text
    assert "required: [instance, ref]" in brief.text
    assert "Generate a lowercase UUID once" not in brief.text

    full = assemble(
        example_project,
        "core.create-note",
        inputs={"instance": "core", "question": "Which voltage was used?"},
        received=root.delivered,
    )
    assert "Which voltage was used?" in full.text
    assert "Generate a lowercase UUID once" in full.text
    assert "Reading notes and their relationships" in full.text
    assert "notes.save" in full.text
    assert "Create a disposable test project" not in full.text


def test_core_context_selected_for_delegated_methods(example_project):
    architect = assemble(
        example_project,
        "lab.code.discuss.architecture",
        mode="delegated",
        inputs={"question": "What preserves exact references?"},
    )
    assert "Choosing and executing a skill" in architect.text
    assert "Reading notes and their relationships" in architect.text
    assert "Compare feasible designs" in architect.text

    investigator = assemble(
        example_project,
        "lab.research.investigate",
        mode="delegated",
        inputs={"question": "Which voltage was used?", "scope": "Trial record"},
    )
    assert "Choosing and executing a skill" in investigator.text
    assert "Reading notes and their relationships" not in investigator.text
    assert "Create a disposable test project" not in investigator.text
    assert "Reconcile conflicting records" in investigator.text
    assert "Verify a single claim" in investigator.text
    assert "Compare the cited wording" not in investigator.text


def test_core_note_contracts_reject_incomplete_or_extra_fields(example_project):
    resolved = resolve(example_project, "core.create-note")
    inputs = {"instance": "core", "question": "Which voltage was used?"}
    validate_inputs(resolved, inputs)
    with pytest.raises(EngineError):
        validate_inputs(resolved, {"instance": "core"})
    with pytest.raises(EngineError):
        validate_inputs(resolved, {**inputs, "unrecognized": True})

    result = {"instance": "core", "ref": "9834adc9-9af0-46c1-8c28-a877a8520f09@1"}
    validate_outputs(resolved, result)
    with pytest.raises(EngineError):
        validate_outputs(resolved, {**result, "ref": "9834adc9-9af0-46c1-8c28-a877a8520f09"})
    with pytest.raises(EngineError):
        validate_outputs(resolved, {**result, "unrecognized": True})


def test_first_extension_walkthrough(tmp_path):
    from flowkit.engine.packages import install_package, load_project, select_package

    guide = (CORE / "instructions/create-extension.md").read_text(encoding="utf-8")
    manifest_text, project_text = [
        section.split("```", 1)[0] for section in guide.split("```yaml\n")[1:]
    ]
    source = tmp_path / "reading-notes"
    instructions = source / "instructions"
    instructions.mkdir(parents=True)
    (source / "extension.yaml").write_text(manifest_text, encoding="utf-8")
    method = next(line[2:] for line in guide.splitlines() if line.startswith("> "))
    (instructions / "check.md").write_text(method, encoding="utf-8")

    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / "flowkit.yaml").write_text(project_text, encoding="utf-8")
    install_package(project_root, CORE)
    install_package(project_root, source)
    project = load_project(project_root)

    inputs = {
        "passage": "The motor reaches 60 rpm at 12 V.",
        "claim": "The motor reaches 60 rpm at 12 V.",
    }
    team = assemble(project, "team.check", inputs=inputs)
    personal = assemble(project, "personal.check", inputs=inputs)
    quotation_rule = "Include a short quotation from the passage"
    assert method in team.text
    assert method in personal.text
    assert quotation_rule in team.text
    assert quotation_rule not in personal.text

    resolved = resolve(project, "team.check")
    validate_outputs(resolved, {"verdict": "supported", "reason": "The passage states 60 rpm."})
    with pytest.raises(EngineError):
        validate_inputs(resolved, {"claim": inputs["claim"]})
    with pytest.raises(EngineError):
        validate_inputs(resolved, {**inputs, "unrecognized": True})

    # The new release changes only the team instance's method.
    new_method = method + " Include any relevant uncertainty."
    (source / "extension.yaml").write_text(
        manifest_text.replace("version: 0.1.0", "version: 0.1.1"), encoding="utf-8",
    )
    (instructions / "check.md").write_text(new_method, encoding="utf-8")
    install_package(project_root, source)
    select_package(project_root, "team", "reading-notes@0.1.1", "reading-notes@0.1.0")
    project = load_project(project_root)
    team = assemble(project, "team.check", inputs=inputs)
    personal = assemble(project, "personal.check", inputs=inputs)
    assert new_method in team.text
    assert quotation_rule in team.text
    assert new_method not in personal.text
    assert method in personal.text
    assert quotation_rule not in personal.text
