from copy import deepcopy

import pytest
import yaml

from flowkit.engine.context.routing import normalize_uses, resolve, split_address, validate_inputs, validate_outputs
from flowkit.engine.model import EngineError, Instance, Package, Project


def skill(*, use=None, required=None):
    value = {
        "description": "A skill",
        "inputs": {
            "schema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {"question": {"type": "string"}, "scope": {"type": "string"}},
                "required": required if required is not None else ["question"],
            },
        },
        "instructions": {"text": "Method."},
        "outputs": {
            "schema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {"answer": {"type": "string"}},
                "required": ["answer"],
            },
        },
    }
    if use is not None:
        value["use"] = use
    return value


@pytest.fixture
def project(tmp_path):
    demo = Package(
        ref="demo@1.0.0", root=tmp_path / "demo", digest="demo", manifest={
            "skills": {
                "discuss": skill(use={"architecture": {"required_inputs": ["scope"]}}),
                "architecture": skill(),
                "implement": skill(use={"decide": {"target": "discuss", "instructions": {"text": "Clarify."}}}),
            },
        },
    )
    study = Package(
        ref="study@1.0.0", root=tmp_path / "study", digest="study", manifest={
            "skills": {"investigate": skill(use=["check"]), "check": skill()},
        },
    )
    for package in (demo, study):
        package.root.mkdir()
        (package.root / "extension.yaml").write_text(yaml.safe_dump(package.manifest, sort_keys=False), encoding="utf-8")
    return Project(root=tmp_path, config={}, spaces={}, instances={
        "lab.code": Instance(address="lab.code", package=demo, space={}, config={
            "use": {"research": {"target": "lab.research.investigate", "assemble": ["when_to_research"]}},
            "instructions": {"discuss.architecture": {"append": ["use.research"]}},
        }),
        "lab.research": Instance(address="lab.research", package=study, space={}, config={}),
        "sandbox.code": Instance(address="sandbox.code", package=demo, space={}, config={}),
    })


def test_local_routes_validate_narrowed_inputs_without_mutating_definition(project):
    direct = resolve(project, "lab.code.architecture")
    before = deepcopy(direct.skill["inputs"]["schema"])
    derived = resolve(project, "lab.code.discuss.architecture")
    assert derived.address == "lab.code.discuss.architecture"
    assert derived.path == "discuss.architecture"
    assert derived.name == direct.name == "architecture"
    assert derived.skill == direct.skill
    assert derived.required_inputs == ["scope"]
    assert derived.input_schema["required"] == ["question", "scope"]
    assert direct.input_schema == before == direct.skill["inputs"]["schema"]
    validate_inputs(direct, {"question": "Which design?"})
    validate_inputs(derived, {"question": "Which design?", "scope": "Current version."})
    with pytest.raises(EngineError):
        validate_inputs(derived, {"question": "Which design?"})
    with pytest.raises(EngineError):
        validate_inputs(derived, {"question": 123, "scope": "Current version."})
    with pytest.raises(EngineError):
        validate_inputs(derived, {"question": "Which design?", "scope": "Current version.", "extra": True})
    validate_outputs(derived, {"answer": "Result."})
    with pytest.raises(EngineError):
        validate_outputs(derived, {"answer": 1})


def test_conjunction_with_existing_alternatives(project):
    schema = project.instances["lab.code"].package.manifest["skills"]["architecture"]["inputs"]["schema"]
    schema.pop("required")
    schema["properties"]["basis"] = {"type": "string"}
    schema["anyOf"] = [{"required": ["question"]}, {"required": ["basis"]}]
    package = project.instances["lab.code"].package
    (package.root / "extension.yaml").write_text(
        yaml.safe_dump(package.manifest, sort_keys=False), encoding="utf-8"
    )
    derived = resolve(project, "lab.code.discuss.architecture")
    validate_inputs(derived, {"question": "Which design?", "scope": "Current version."})
    validate_inputs(derived, {"basis": "decision@1", "scope": "Current version."})
    with pytest.raises(EngineError):
        validate_inputs(derived, {"scope": "Current version."})


def test_local_alias_selects_target_and_keeps_occurrence_path(project):
    resolved = resolve(project, "lab.code.implement.decide")
    assert resolved.name == "discuss"
    assert resolved.path == "implement.decide"
    assert resolved.edge["instructions"] == {"text": "Clarify."}
    child = resolve(project, "lab.code.implement.decide.architecture")
    assert child.path == "implement.decide.architecture"
    assert "instructions" not in child.edge
    assert child.required_inputs == ["scope"]


def test_external_alias_requires_exact_occurrence_and_resets_local_path(project):
    resolved = resolve(project, "lab.code.discuss.architecture.research")
    assert resolved.address == "lab.code.discuss.architecture.research"
    assert resolved.instance.address == "lab.research"
    assert resolved.path == resolved.name == "investigate"
    assert resolved.edge == {}
    assert [instance.address for instance in resolved.chain] == ["lab.code", "lab.research"]
    child = resolve(project, "lab.code.discuss.architecture.research.check")
    assert child.instance.address == "lab.research"
    assert child.path == "investigate.check"
    assert child.name == "check"
    for unavailable in ("lab.code.architecture.research", "sandbox.code.discuss.architecture.research"):
        with pytest.raises(EngineError) as error:
            resolve(project, unavailable)
        assert error.value.code == "unknown_skill"


def test_external_alias_to_local_occurrence_uses_target_edge(project):
    project.instances["lab.code"].config["use"]["research"]["target"] = "sandbox.code.discuss.architecture"
    resolved = resolve(project, "lab.code.discuss.architecture.research")
    assert resolved.instance.address == "sandbox.code"
    assert resolved.path == "discuss.architecture"
    assert resolved.required_inputs == ["scope"]


def test_external_alias_cycle_is_rejected(project):
    address = "lab.code.discuss.architecture.research"
    project.instances["lab.code"].config["use"]["research"]["target"] = address
    with pytest.raises(EngineError) as error:
        resolve(project, address)
    assert error.value.code == "route_cycle"
    assert error.value.details["chain"] == [address, address]


def test_local_use_cycles_are_finite_when_path_is_explicit(project):
    skills = project.instances["lab.code"].package.manifest["skills"]
    skills["architecture"]["use"] = ["discuss"]
    resolved = resolve(project, "lab.code.discuss.architecture.discuss.architecture")
    assert resolved.name == "architecture"
    assert resolved.path == "discuss.architecture.discuss.architecture"


def test_excessively_long_local_route_is_rejected(project):
    with pytest.raises(EngineError) as error:
        resolve(project, "lab.code" + ".discuss.architecture" * 2049)
    assert error.value.code == "route_limit"


def test_longest_instance_prefix_and_exact_instance(project):
    shorter = project.instances["lab.code"]
    project.instances["lab"] = Instance("lab", shorter.package, {}, {})
    instance, suffix = split_address(project, "lab.code.discuss")
    assert instance.address == "lab.code"
    assert suffix == "discuss"
    instance, suffix = split_address(project, "lab.code")
    assert instance.address == "lab.code"
    assert suffix == ""
    with pytest.raises(EngineError):
        resolve(project, "lab.code")


def test_required_fields_must_exist_on_target(project):
    skills = project.instances["lab.code"].package.manifest["skills"]
    skills["discuss"]["use"]["architecture"]["required_inputs"] = ["absent"]
    with pytest.raises(EngineError) as error:
        resolve(project, "lab.code.discuss.architecture")
    assert error.value.code == "invalid_use"
    assert error.value.details["fields"] == ["absent"]


def test_use_normalization_preserves_declaration_order_and_defaults():
    assert list(normalize_uses(["second", "first"], "skill")) == ["second", "first"]
    assert normalize_uses({"review": {}, "prepare": {"target": "draft"}}, "skill") == {
        "review": {"target": "review"},
        "prepare": {"target": "draft"},
    }


@pytest.mark.parametrize("uses", [
    ["repeat", "repeat"], ["bad.name"], [1], {"alias": "target"}, {"alias": {"extra": True}},
    {"alias": {"target": "../other"}}, {"alias": {"required_inputs": "field"}},
    {"alias": {"required_inputs": ["field", "field"]}}, {"alias": {"instructions": "bad"}},
    {"alias": {"assemble": "bad"}}, {"alias": {"assemble": [None]}},
])
def test_invalid_use_declarations_fail(uses):
    with pytest.raises(EngineError) as error:
        normalize_uses(uses, "skill")
    assert error.value.code == "invalid_use"


def test_invalid_instruction_patch_reports_exact_path(project):
    project.instances["lab.code"].config["instructions"]["discuss.architecture"] = "invalid"
    with pytest.raises(EngineError) as error:
        resolve(project, "lab.code.discuss.architecture.research")
    assert error.value.code == "invalid_use"
    assert error.value.details["where"] == "lab.code.discuss.architecture"
