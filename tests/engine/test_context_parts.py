from pathlib import Path

import pytest

from flowkit.engine.context.parts import Part, expand, validate_assemblies
from flowkit.engine.model import EngineError, Instance, Package, Project


def mounted(tmp_path, *, assemblies=None, config=None, space=None):
    root = tmp_path / "package"
    root.mkdir(exist_ok=True)
    package = Package("test@1.0.0", root, {"assemblies": assemblies or {}}, "")
    return Instance("lab.test", package, config or {}, space or {})


def texts(parts):
    return [part.text for part in parts]


def test_ordered_groups_and_origin(tmp_path):
    instance = mounted(
        tmp_path,
        assemblies={
            "shared": {"file": "rules.md"},
            "group": {"assemble": ["shared", "mounted", "shared"]},
        },
        config={"assemblies": {"mounted": {"file": "rules.md"}}},
    )
    (instance.package.root / "rules.md").write_text("Package\n")
    (tmp_path / "rules.md").write_text("Project\n")
    project = Project(tmp_path, {}, {instance.address: instance})
    parts = expand(
        instance,
        [{"assemble": ["local", "group"], "local": {"text": "Local"}},
         {"text": "Last"}],
        project=project, where="lab.test.check",
    )
    assert texts(parts) == ["Local", "Package\n", "Project\n", "Package\n", "Last"]
    assert parts[1].source == "package:test@1.0.0:rules.md"
    assert parts[2].source == "project:rules.md"
    assert texts(expand(instance, [{"file": "rules.md"}], project=project,
                        where="lab.test.check", local=True)) == ["Project\n"]


def test_section_local_names_take_precedence(tmp_path):
    instance = mounted(tmp_path, assemblies={"rule": {"text": "Package"}})
    parts = expand(instance, [
        {"assemble": ["rule"], "rule": {"text": "Section"}},
        {"assemble": ["rule"]},
    ], where="lab.test.check")
    assert texts(parts) == ["Section", "Package"]


def test_ambiguous_mounted_name(tmp_path):
    instance = mounted(tmp_path, assemblies={"rule": {"text": "Package"}},
                       config={"assemblies": {"rule": {"text": "Project"}}})
    with pytest.raises(EngineError) as error:
        validate_assemblies(instance)
    assert error.value.code == "ambiguous_assembly"
    assert error.value.details["reference"] == "rule"


def test_replacement_and_append(tmp_path):
    instance = mounted(
        tmp_path,
        assemblies={"method": {"assemble": ["handoff"]}, "handoff": {"text": "Package"}},
        config={"assemblies": {"team": {"text": "Team"}, "evidence": {"text": "Evidence"}},
                "use": {"research": {"target": "other.investigate"}}},
    )
    result = expand(instance, [{"assemble": ["method"]}, {"text": "Next"}],
                    where="lab.test.implement.prepare",
                    overrides={"replace": {"handoff": "team"},
                               "append": ["use.research", "evidence"]})
    assert texts(result) == ["Team", "Next", "", "Evidence"]
    assert result[2] == Part("use.research", "", "use.research")
    with pytest.raises(EngineError) as error:
        expand(instance, [{"assemble": ["use.research"]}], where="lab.test.check")
    assert error.value.code == "unknown_assembly"


@pytest.mark.parametrize("names", [[], ["handoff", "handoff"]])
def test_bad_replacement_count(tmp_path, names):
    instance = mounted(tmp_path, assemblies={"handoff": {"text": "One"}, "team": {"text": "Two"}})
    with pytest.raises(EngineError) as error:
        expand(instance, [{"assemble": names}], where="lab.test.check",
               overrides={"replace": {"handoff": "team"}})
    assert error.value.code == "invalid_replacement"
    assert error.value.details["matches"] == len(names)
    assert error.value.details["where"] == "lab.test.check"


def test_recursive_unused_assemblies(tmp_path):
    instance = mounted(tmp_path, assemblies={
        "unused": {"assemble": ["second"]},
        "second": {"assemble": ["unused"]},
    })
    with pytest.raises(EngineError) as error:
        validate_assemblies(instance)
    assert error.value.code == "assembly_cycle"
    assert error.value.details["chain"] == ["unused", "second", "unused"]


def test_project_space_and_core(tmp_path):
    instance = mounted(
        tmp_path,
        config={"name": "Design", "project": {
            "description": "project.md", "instructions": "rules.md",
            "code": "checkout", "documentation": "docs",
        }},
        space={"description": "Lab", "instructions": "Careful"},
    )
    (tmp_path / "project.md").write_text("Description")
    (tmp_path / "rules.md").write_text("Rules")
    core = Instance("base", Package("core@1.0.0", Path(tmp_path), {
        "assemblies": {"execution": {"assemble": ["guide"]}, "guide": {"text": "Core"}},
    }, ""), {})
    project = Project(tmp_path, {}, {instance.address: instance, core.address: core})
    assembly = {"assemble": [
        "core.execution", "instance.metadata", "project.description",
        "project.instructions", "project.code", "project.documentation",
        "space.description", "space.instructions",
    ]}
    parts = expand(instance, [assembly], project=project, where="lab.test.check")
    assert parts[0].text == "Core"
    assert "lab.test" in parts[1].text and "Design" in parts[1].text
    assert texts(parts[2:]) == ["Description", "Rules", "Project code: checkout",
                               "Project documentation: docs", "Lab", "Careful"]
    assert expand(instance, [assembly], where="lab.test.check") == []


def test_missing_name_reports_route(tmp_path):
    instance = mounted(tmp_path)
    with pytest.raises(EngineError) as error:
        expand(instance, [{"assemble": ["missing"]}], where="lab.test.check")
    assert error.value.code == "unknown_assembly"
    assert error.value.details == {"where": "lab.test.check", "reference": "missing"}


def test_cycle_through_replacement(tmp_path):
    instance = mounted(tmp_path, assemblies={
        "start": {"text": "Original"},
        "group": {"assemble": ["start"]},
    })
    with pytest.raises(EngineError) as error:
        expand(instance, [{"assemble": ["start"]}], where="lab.test.check",
               overrides={"replace": {"start": "group"}})
    assert error.value.code == "assembly_cycle"
    assert error.value.details["chain"] == ["start", "group", "start"]


@pytest.mark.parametrize("large", [False, True])
def test_expansion_limits(tmp_path, large):
    assemblies = {"a0": {"text": "Start"}}
    depth = 14 if large else 110
    for index in range(1, depth):
        assemblies[f"a{index}"] = {"assemble": [f"a{index - 1}"] * (2 if large else 1)}
    instance = mounted(tmp_path, assemblies=assemblies)
    with pytest.raises(EngineError) as error:
        expand(instance, [{"assemble": [f"a{depth - 1}"]}], where="lab.test.check")
    assert error.value.code == "assembly_limit"


def test_validate_unused_local_declarations(tmp_path):
    instance = mounted(tmp_path, assemblies={
        "method": {"assemble": [], "unused": {"assemble": ["missing"]}},
    })
    with pytest.raises(EngineError) as error:
        validate_assemblies(instance)
    assert error.value.code == "unknown_assembly"
    assert error.value.details["reference"] == "missing"


def test_static_validation_keeps_dynamic_sources_deferred(tmp_path):
    instance = mounted(tmp_path)
    assert texts(expand(instance, [{"assemble": ["core.execution", "project.instructions"]}],
                        where="test.instructions")) == []
    with pytest.raises(EngineError) as error:
        expand(instance, [{"assemble": [], "unused": {"file": "missing.md"}}],
               where="test.instructions")
    assert error.value.details["where"] == "test.instructions"
    assert error.value.details["reference"] == "unused"


def test_core_selection_prefers_named_mount(tmp_path):
    instance = mounted(tmp_path)
    first = Instance("core", Package("core@1.0.0", tmp_path, {
        "assemblies": {"guide": {"text": "Selected"}},
    }, ""), {})
    second = Instance("other", Package("core@2.0.0", tmp_path, {
        "assemblies": {"guide": {"text": "Other"}},
    }, ""), {})
    project = Project(tmp_path, {}, {instance.address: instance, "core": first, "other": second})
    sections = [{"assemble": ["core.guide"]}]
    assert texts(expand(instance, sections, project=project, where="lab.test.check")) == ["Selected"]

    project.instances["alternate"] = project.instances.pop("core")
    with pytest.raises(EngineError) as error:
        expand(instance, sections, project=project, where="lab.test.check")
    assert error.value.code == "ambiguous_assembly"
    assert error.value.details["reference"] == "core.guide"
