"""The bundled ontology is installed independently of domain instances."""
import pytest

from flowkit import packages
from flowkit.engine import Engine
from flowkit.storage import Store
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump


def test_bootstrap_initial_and_existing_workspace(tmp_path):
    store = Store(tmp_path, create=True)
    store.close()
    engine = Engine(tmp_path)
    core = engine.store.get("package", "core@0.1.1")
    assert list(core["manifest"]["material_types"]) == ["core.note"]
    assert len(core["manifest"]["relation_types"]) == 6
    assert packages.public_skills(core).keys() == {"flowkit"}
    assert engine.store.list("instance") == []
    engine.close()
    engine = Engine(tmp_path, create=True)
    assert engine.store.list("package") == [core]
    engine.close()


def test_bootstrap_preserves_conflicting_version(tmp_path):
    store = Store(tmp_path, create=True)
    conflict = {"id": "core@0.1.1", "digest": "foreign"}
    store.put("package", conflict["id"], conflict)
    store.close()
    with pytest.raises(FlowError, match="different content"):
        Engine(tmp_path)
    store = Store(tmp_path)
    assert store.get("package", conflict["id"]) == conflict
    store.close()


def test_reopening_uses_cached_package_without_yaml_loading(tmp_path, monkeypatch):
    Engine(tmp_path, create=True).close()
    monkeypatch.setattr(packages, "read_package", lambda *_: pytest.fail("reparsed bundle"))
    monkeypatch.setattr("flowkit.storage.load", lambda *_: pytest.fail("parsed stored package"))
    Engine(tmp_path).close()


def test_sync_exports_only_common_harness(tmp_path):
    engine = Engine(tmp_path, create=True)
    assert engine.call("workspace.sync") == {"view_errors": []}
    assert (tmp_path / ".agents/skills/flowkit/SKILL.md").is_file()
    assert (tmp_path / ".flowkit/packages/core/0.1.1/ontology.yaml").is_file()
    assert list((tmp_path / ".agents/skills").iterdir()) == [tmp_path / ".agents/skills/flowkit"]
    engine.close()


def ontology_package(tmp_path, ontology):
    (tmp_path / "extension.yaml").write_text(dump({
        "format_version": 1, "id": "sample", "version": "0.1.0",
        "skill": "sample/SKILL.md", "material_types": "ontology/definitions.yaml"}))
    (tmp_path / "sample").mkdir()
    (tmp_path / "sample/SKILL.md").write_text("---\nname: sample\ndescription: Sample\n---\nSample")
    (tmp_path / "ontology").mkdir()
    (tmp_path / "ontology/definitions.yaml").write_text(dump(ontology))
    (tmp_path / "ontology/rules.md").write_text("Rules")
    return tmp_path


def test_structured_ontology_paths_and_endpoint_declarations(tmp_path):
    path = ontology_package(tmp_path, {
        "types": {"sample.note": {"description": "Plain prose", "instructions": "rules.md"}},
        "relations": {"sample.about": {"description": "rules.md", "from": ["sample.note"], "to": ["instance"]}}})
    manifest = packages.read_package(path)["manifest"]
    assert manifest["material_types"]["sample.note"]["instructions"] == "ontology/rules.md"
    assert manifest["material_types"]["sample.note"]["description"] == "Plain prose"
    assert manifest["relation_types"]["sample.about"] == {
        "description": "ontology/rules.md", "from": ["sample.note"], "to": ["instance"]}


@pytest.mark.parametrize("ontology", [
    {"types": {"other.note": {"description": "Foreign"}}},
    {"types": {"sample.note": {"description": "Prose", "unknown": True}}},
    {"relations": {"other.link": {"description": "rules.md"}}},
    {"relations": {"sample.link": {"description": "../rules.md"}}},
    {"relations": {"sample.link": {"description": "rules.md", "unknown": True}}},
    {"relations": {"sample.link": {"description": "rules.md", "from": ["instance"]}}},
    {"types": [], "relations": {}},
    {"types": {}, "unknown": {}},
])
def test_structured_ontology_rejects_malformed_definitions(tmp_path, ontology):
    with pytest.raises(FlowError):
        packages.read_package(ontology_package(tmp_path, ontology))


def test_bootstrap_exports_immediately_and_preserves_unmanaged_harness(tmp_path):
    harness = tmp_path / ".agents/skills/flowkit/SKILL.md"
    harness.parent.mkdir(parents=True)
    harness.write_text("User-owned instructions")
    engine = Engine(tmp_path, create=True)
    assert harness.read_text() == "User-owned instructions"
    assert engine.bootstrap_view_errors
    result = engine.call("extension.list")
    assert result["committed"] is True
    assert result["view_errors"]
    assert engine.store.get("package", "core@0.1.1")
    engine.close()


def test_init_exports_harness_without_call(tmp_path):
    engine = Engine(tmp_path, create=True)
    assert (tmp_path / ".agents/skills/flowkit/SKILL.md").is_file()
    engine.close()
