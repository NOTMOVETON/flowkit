"""The bundled ontology is installed independently of domain instances."""
from pathlib import Path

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
    core = engine.store.get("package", "core@0.1.5")
    assert list(core["manifest"]["material_types"]) == ["core.note"]
    assert len(core["manifest"]["relation_types"]) == 6
    assert packages.public_skills(core).keys() == {"flowkit"}
    assert engine.store.list("instance") == []
    engine.close()
    engine = Engine(tmp_path, create=True)
    first, second, third, fourth, current = engine.store.list("package")
    assert first["id"] == "core@0.1.1"
    assert second["id"] == "core@0.1.2"
    assert third["id"] == "core@0.1.3"
    assert fourth["id"] == "core@0.1.4"
    assert current == core
    engine.close()


@pytest.mark.parametrize("package_id", ["core@0.1.1", "core@0.1.2", "core@0.1.3", "core@0.1.4", "core@0.1.5"])
def test_bootstrap_preserves_conflicting_version(tmp_path, package_id):
    store = Store(tmp_path, create=True)
    conflict = {"id": package_id, "digest": "foreign"}
    store.put("package", conflict["id"], conflict)
    store.close()
    with pytest.raises(FlowError, match="different content"):
        Engine(tmp_path)
    store = Store(tmp_path)
    assert store.list("package") == [conflict]
    store.close()


@pytest.mark.parametrize(("version", "digest"), [
    ("0.1.1", "19d25f1f839034268a961c90d6b4389a69b38f075c3e65d5e0ca0eddc9fe3ff5"),
    ("0.1.2", "a626db4a5647bbf22de11efe54f2011b40d8f051f166c4293dc7b5f564113ddb"),
    ("0.1.3", "41e36a2e8b57f6b430e845dcabe677b961e7745582e7f0f54f1223cc5f3976a7"),
    ("0.1.4", "6cf99be9742fdcbacd5f7456a3c1a0fe8f7ce08fb1cfbb1411277d7d6e667d17"),
])
def test_bootstrap_upgrades_workspace_with_previous_core(tmp_path, version, digest):
    bundled = Path(packages.__file__).with_name("bundled")
    legacy = packages.read_package(bundled / f"core-{version}")
    assert legacy["digest"] == digest
    entry = "skills/flowkit/SKILL.md"
    store = Store(tmp_path, create=True)
    store.put("package", legacy["id"], legacy)
    for path, content in legacy["files"].items():
        if path.startswith("skills/flowkit/"):
            store._write_view(f".agents/{path}", content)
    store.close()

    engine = Engine(tmp_path)
    try:
        assert not engine.bootstrap_view_errors
        assert engine.store.get("package", legacy["id"]) == legacy
        current = packages.bundled_core()
        assert engine.store.get("package", "core@0.1.5") == current
        assert (tmp_path / ".agents" / entry).read_bytes() == (bundled / "core" / entry).read_bytes()
        exported = tmp_path / ".flowkit/packages/core" / version
        for path, content in legacy["files"].items():
            assert (exported / path).read_text() == content
            if path.startswith("skills/flowkit/") and path not in current["files"]:
                assert not (tmp_path / ".agents" / path).exists()
    finally:
        engine.close()


def test_reopening_uses_cached_package_without_yaml_loading(tmp_path, monkeypatch):
    Engine(tmp_path, create=True).close()
    monkeypatch.setattr(packages, "read_package", lambda *_: pytest.fail("reparsed bundle"))
    monkeypatch.setattr("flowkit.storage.load", lambda *_: pytest.fail("parsed stored package"))
    Engine(tmp_path).close()


def test_sync_exports_only_common_harness(tmp_path):
    engine = Engine(tmp_path, create=True)
    assert engine.call("workspace.sync") == {"view_errors": []}
    skill = tmp_path / ".agents/skills/flowkit"
    source = Path(packages.__file__).with_name("bundled") / "core/skills/flowkit"
    source_files = {path.relative_to(source): path.read_bytes() for path in source.rglob("*") if path.is_file()}
    exported_files = {path.relative_to(skill): path.read_bytes() for path in skill.rglob("*") if path.is_file()}
    assert exported_files == source_files
    assert (tmp_path / ".flowkit/packages/core/0.1.1/ontology.yaml").is_file()
    assert (tmp_path / ".flowkit/packages/core/0.1.2/ontology.yaml").is_file()
    assert (tmp_path / ".flowkit/packages/core/0.1.3/ontology.yaml").is_file()
    assert (tmp_path / ".flowkit/packages/core/0.1.4/ontology.yaml").is_file()
    assert (tmp_path / ".flowkit/packages/core/0.1.5/ontology.yaml").is_file()
    assert list((tmp_path / ".agents/skills").iterdir()) == [skill]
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
    assert engine.store.get("package", "core@0.1.5")
    engine.close()


def test_init_exports_harness_without_call(tmp_path):
    engine = Engine(tmp_path, create=True)
    assert (tmp_path / ".agents/skills/flowkit/SKILL.md").is_file()
    engine.close()
