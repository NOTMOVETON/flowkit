"""Verify public contracts and private methods against installed extensions."""

import pytest
import yaml

from flowkit.engine import packages
from flowkit.engine.context import assemble, resolve, validate_project
from flowkit.engine.model import EngineError
from flowkit.engine.packages import install_package, load_project


def _contract(**fields):
    schema = {"type": "object", "additionalProperties": False, "properties": fields}
    return {"schema": schema}


def _method(text, **fields):
    return {
        "description": "A reusable activity.",
        "instructions": {"text": text},
        "inputs": _contract(**fields),
        "outputs": _contract(),
    }


def _install(root, *, config=None, **package):
    source = root / "extension"
    source.mkdir(exist_ok=True)
    release = {"format": 1, "id": "sample", "version": "1.0.0", "process": "work", **package}
    (source / "extension.yaml").write_text(yaml.safe_dump(release, sort_keys=False), encoding="utf-8")
    install_package(root, source)
    instance = {"package": "sample@1.0.0", **(config or {})}
    project = {"format": 1, "entry": ["team"], "instances": {"team": instance}}
    (root / "flowkit.yaml").write_text(yaml.safe_dump(project, sort_keys=False), encoding="utf-8")
    return load_project(root)


def test_operation_contract_is_available_even_without_a_skill_and_never_runs(tmp_path):
    source = tmp_path / "extension"
    source.mkdir()
    marker = tmp_path / "unexpected"
    (source / "handler.py").write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).touch()\n", encoding="utf-8",
    )
    schema = "# Shared across tools\ntype: object\nadditionalProperties: false\nproperties: {}\n"
    (source / "contract.yaml").write_text(schema, encoding="utf-8")
    operation = {
        "description": "Record an event.",
        "handler": "handler.py",
        "inputs": {"schema": "contract.yaml", "assemble": ["limits"]},
        "outputs": _contract(receipt={"type": "string"}),
    }
    project = _install(
        tmp_path, assemblies={"limits": {"text": "No external actions."}},
        operations={"record": operation},
        skills={"one": {**_method("Do one."), "operations": ["record"]}, "two": _method("Do two.")},
    )
    for result in (assemble(project, "team.record", mode="brief"),
                   assemble(project, "team.one", mode="delegated")):
        assert "Record an event." in result.text
        assert schema in result.text
        assert result.text.index(schema) < result.text.index("No external actions.")
        assert "receipt" in result.text
        assert "handler.py" not in result.text
        assert "unexpected" not in result.text
    assert schema not in assemble(project, "team.two").text
    assert "Record an event." in assemble(project).text
    assert not marker.exists()


def test_instance_override_can_replace_an_edge_addition_without_changing_the_skill(tmp_path):
    caller = _method("Decide whether to proceed.")
    caller["use"] = {"prepare": {
        "target": "draft", "required_inputs": ["scope"], "assemble": ["guidance"],
        "instructions": {"assemble": ["handoff"]},
    }}
    draft = _method("Start preparing.", scope={"type": "string"})
    project = _install(
        tmp_path, skills={"decide": caller, "draft": draft},
        assemblies={"guidance": {"text": "Consider delegating."},
                    "handoff": {"text": "Default handoff."}},
        config={
            "assemblies": {"local": {"text": "Team handoff."}, "rule": {"text": "Keep it short."}},
            "instructions": {"decide.prepare": {"replace": {"handoff": "local"}, "append": ["rule"]}},
        },
    )
    placed = "team.decide.prepare"
    for result in (assemble(project, "team.decide"), assemble(project, placed, mode="brief")):
        assert "Consider delegating." in result.text
        assert "Required on this route" in result.text
        assert "handoff." not in result.text
        assert "Keep it short." not in result.text
        assert "Start preparing." not in result.text
    with pytest.raises(EngineError, match="scope"):
        assemble(project, placed, mode="delegated", inputs={})
    delegated = assemble(project, placed, mode="delegated", inputs={"scope": "A single paragraph."})
    assert delegated.text.index("Start preparing.") < delegated.text.index("Team handoff.")
    assert delegated.text.index("Team handoff.") < delegated.text.index("Keep it short.")
    assert "Consider delegating." not in delegated.text
    assert "Default handoff." not in delegated.text
    direct = assemble(project, "team.draft", inputs={})
    assert "Start preparing." in direct.text
    assert "handoff." not in direct.text
    assert "Keep it short." not in direct.text


def test_task_values_are_opaque_and_yaml_fences_survive_embedded_markdown(tmp_path):
    task = _method(
        "Use {{ task.question }} and {{ task.options.level }}. Items = {{ task.items }}.",
        question={"type": "string"}, options={"type": "object"}, items={"type": "array"},
    )
    project = _install(tmp_path, skills={"start": task})
    text = assemble(project, "team.start", mode="delegated").text
    assert "[task.question not supplied]" in text
    text = assemble(
        project, "team.start", mode="delegated",
        inputs={"question": "{{ task.options.level }}", "options": {"level": "high"},
                "items": ["α", "```\ncommand"]},
    ).text
    assert 'Use {{ task.options.level }} and high. Items = ["α",' in text
    assert "````yaml\n" in text
    assert "\\u0060" in text
    assert text.count("````") == 2


@pytest.mark.parametrize("variable", [
    "task.undeclared", "task.options.unknown", "team.start.description", "os.environ",
])
def test_private_or_undeclared_template_fields_fail_before_use(tmp_path, variable):
    task = _method("Read {{ " + variable + " }}.", options=_contract(level={"type": "string"})["schema"])
    with pytest.raises(EngineError) as error:
        _install(tmp_path, skills={"start": task})
    assert error.value.code == "invalid_template"
    assert error.value.details["name"] == variable


def test_project_links_validate_caller_fields_during_binding(example_root):
    (example_root / "caller.md").write_text("Inspect {{ task.secret }}", encoding="utf-8")
    with pytest.raises(EngineError) as error:
        load_project(example_root)
    assert error.value.code == "invalid_template"
    assert error.value.details == {"source": "project:caller.md", "name": "task.secret"}


def test_project_documents_are_data_and_explicit_rules_can_reference_a_description(example_root):
    opaque = "{{ unknown.file }}\n{{ task.question }}"
    (example_root / "docs/project.md").write_text(opaque, encoding="utf-8")
    (example_root / "caller.md").write_text(
        "Try {{ lab.research.investigate.description }}", encoding="utf-8",
    )
    project = load_project(example_root)
    route = "lab.code.discuss.architecture.research"
    target = resolve(project, route)
    assert [item.address for item in target.chain] == ["lab.code", "lab.research"]
    assert target.address == route and target.path == "investigate"
    caller = assemble(project, "lab.code.discuss.architecture")
    assert opaque in caller.text
    brief = assemble(project, route, mode="brief")
    assert "Try " + target.skill["description"] in brief.text
    assert opaque not in brief.text
    delegated = assemble(project, route, mode="delegated")
    assert opaque not in delegated.text
    assert "Try " + target.skill["description"] not in delegated.text
    assert "Compare feasible designs" not in delegated.text


def test_entry_link_guidance_is_an_acknowledgeable_parent(tmp_path):
    project = _install(
        tmp_path, entry="welcome", skills={"welcome": _method("Start here."), "work": _method("Work.")},
        config={
            "assemblies": {"guidance": {"text": "Use the work activity."}},
            "use": {"next": {"target": "team.work", "assemble": ["guidance"]}},
            "instructions": {"welcome": {"append": ["use.next"]}},
        },
    )
    first = assemble(project)
    assert "Use the work activity." in first.text
    warm = assemble(project, "team.work", received=first.delivered)
    assert "Work." in warm.text
    assert "Use the work activity." not in warm.text
    assert "use.next" not in warm.text
    full = assemble(project, "team.work", received=first.delivered, full=True)
    assert "Use the work activity." in full.text


def test_schema_read_reuse_is_limited_to_one_validation(example_project, monkeypatch):
    seen = []
    original = packages.schema_for

    def trace(package, contract):
        seen.append((package.ref, id(contract)))
        return original(package, contract)

    monkeypatch.setattr(packages, "schema_for", trace)
    validate_project(example_project)
    first = seen.copy()
    assert first and len(set(first)) == len(first)
    validate_project(example_project)
    assert seen == first + first
