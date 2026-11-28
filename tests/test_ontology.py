"""Typed notes retain a shared header and load worker rules only on request."""
from pathlib import Path

import pytest

from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump


def write_yaml(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump(value), encoding="utf-8")
    return str(path)


def package(path, **overrides):
    manifest = {
        "format_version": 1, "id": "ontology", "version": "0.1.0",
        "skill": "ontology/SKILL.md",
        "material_types": {
            "ontology.plain": {"description": "A plain note"},
            "ontology.typed": {
                "description": "A classified note", "instructions": "typed.md",
                "attributes": {
                    "status": {"type": "string", "enum": ["draft", "ready"], "required": True},
                    "count": {"type": "integer", "description": "Optional count"}},
                "relations": {
                    "related": {"description": "Any existing note"},
                    "source": {"description": "A plain source", "targets": ["ontology.plain"]},
                    "legacy": ["*"],
                }},
        },
        "process": {"initial": "work", "states": {
            "work": {"instructions": "stage.md", "actions": {"finish": {"to": "done", "complete": True}}},
            "done": {"instructions": "stage.md", "actions": {}}}},
        **overrides,
    }
    write_yaml(path / "extension.yaml", manifest)
    (path / "ontology").mkdir(exist_ok=True)
    (path / "ontology/SKILL.md").write_text(
        "---\nname: ontology\ndescription: Public entry\n---\nPUBLIC", encoding="utf-8")
    (path / "stage.md").write_text("STAGE_WORKER", encoding="utf-8")
    (path / "typed.md").write_text("TYPE_PRIVATE_RULES", encoding="utf-8")
    return manifest


@pytest.fixture
def env(tmp_path):
    root = tmp_path / "package"
    package(root)
    engine = Engine(tmp_path / "workspace", create=True)
    engine.call("extension.install", {"path": str(root)})
    config = write_yaml(tmp_path / "instance.yaml", {
        "format_version": 1, "id": "project", "extension": "ontology@0.1.0"})
    engine.call("instance.register", {"path": config})
    yield engine, tmp_path
    engine.close()


def add(engine, tmp_path, kind="ontology.typed", **fields):
    draft = tmp_path / "draft.md"
    draft.write_text("---\n" + dump({"type": kind, "title": "A note", **fields}) + "---\n\nBody\n", encoding="utf-8")
    return engine.call("material.add", {"instance": "project", "path": str(draft)})


def ref(value):
    return {"id": value["id"], "revision": value["revision"]}


def test_shared_header_optional_fields_and_closed_typed_attributes(env):
    engine, tmp_path = env
    plain = add(engine, tmp_path, "ontology.plain")
    header = engine.call("material.get", ref(plain))["header"]
    assert set(header) == {"id", "revision", "type", "title", "relations"}
    assert header["relations"] == []
    typed = add(engine, tmp_path, attributes={"status": "ready"})
    assert engine.call("material.get", ref(typed))["header"]["attributes"] == {"status": "ready"}
    add(engine, tmp_path, attributes={"status": "draft", "count": 3})
    for fields in ({}, {"attributes": {}}, {"attributes": {"status": "other"}},
                   {"attributes": {"status": "ready", "count": "3"}},
                   {"attributes": {"status": "ready", "extra": 1}},
                   {"status": "ready", "attributes": {"status": "ready"}}):
        with pytest.raises(FlowError):
            add(engine, tmp_path, **fields)
    with pytest.raises(FlowError):
        add(engine, tmp_path, "ontology.plain", attributes={"unknown": 1})


def test_named_relations_restrict_labels_and_keep_exact_target_revision(env):
    engine, tmp_path = env
    source = add(engine, tmp_path, "ontology.plain", id="source")
    typed = add(engine, tmp_path, attributes={"status": "draft"})
    relations = [{"relation": label, "target": target["id"], "revision": 1}
                 for label, target in [("source", source), ("related", typed), ("legacy", typed)]]
    linked = add(engine, tmp_path, attributes={"status": "ready"}, relations=relations)
    add(engine, tmp_path, "ontology.plain", id="source", based_on=1)
    graph = engine.call("graph", ref(linked))
    assert all(edge["target"]["revision"] == 1 for edge in graph["edges"])
    assert engine.call("material.get", ref(source))["revision"] == 1
    for relation in ({"relation": "source", "target": typed["id"], "revision": 1},
                     {"relation": "unknown", "target": source["id"], "revision": 1},
                     {"relation": "related", "target": "absent", "revision": 1},
                     {"relation": "related", "target": source["id"]}):
        with pytest.raises(FlowError):
            add(engine, tmp_path, attributes={"status": "ready"}, relations=[relation])
    with pytest.raises(FlowError, match="Undeclared relation"):
        add(engine, tmp_path, "ontology.plain", relations=[relations[0]])


def test_describe_selectors_resolve_rules_without_dumping_worker_ontology(env):
    engine, _ = env
    run = engine.call("run.start", {"instance": "project"})
    descriptions = [engine.call("material.describe", {"type": "ontology.typed", **selector})
                    for selector in ({"instance": "project"}, {"extension": "ontology@0.1.0"}, {"run": run["id"]})]
    assert descriptions[0] == descriptions[1] == descriptions[2]
    description = descriptions[0]
    assert description["instructions"] == "TYPE_PRIVATE_RULES"
    assert description["definition"]["instructions"] == "typed.md"
    assert description["attributes_schema"]["required"] == ["status"]
    assert set(description["header_schema"]["properties"]) == {"id", "revision", "type", "title", "relations", "attributes"}
    assert all(field["description"] for field in description["header_schema"]["properties"].values())
    assert engine.call("material.describe", {"extension": "ontology@0.1.0", "type": "ontology.plain"})["instructions"] is None
    for operation, args in [("extension.describe", {"extension": "ontology@0.1.0"}),
                            ("instance.context", {"instance": "project"}), ("run.context", {"run": run["id"]})]:
        context = engine.call(operation, args)
        assert "TYPE_PRIVATE_RULES" not in dump(context)
        if operation != "extension.describe":
            assert context["material_types"] == ["ontology.plain", "ontology.typed"]
            assert context["material_describe"]["operation"] == "material.describe"
    for selectors in ({}, {"instance": "project", "run": run["id"]}):
        with pytest.raises(FlowError, match="exactly one"):
            engine.call("material.describe", {"type": "ontology.typed", **selectors})
    for bad_type in ([], {}, "ontology.missing"):
        with pytest.raises(FlowError):
            engine.call("material.describe", {"type": bad_type, "extension": "ontology@0.1.0"})


@pytest.mark.parametrize("instruction", ["../secret.md", "/secret.md", "missing.md", "stage.yaml"])
def test_type_instruction_resource_must_be_safe_existing_markdown(tmp_path, instruction):
    root = tmp_path / "package"
    manifest = package(root)
    manifest["material_types"]["ontology.typed"]["instructions"] = instruction
    write_yaml(root / "extension.yaml", manifest)
    engine = Engine(tmp_path / "workspace", create=True)
    try:
        with pytest.raises(FlowError, match="resource|Markdown"):
            engine.call("extension.install", {"path": str(root)})
    finally:
        engine.close()


@pytest.mark.parametrize("attribute", [{"type": "unknown"}, {"type": "integer", "required": "yes"},
                                        {"type": "string", "enum": []}, {"type": "string", "minLength": "bad"}])
def test_attribute_declarations_are_validated_on_install(tmp_path, attribute):
    root = tmp_path / "package"
    manifest = package(root)
    manifest["material_types"]["ontology.typed"]["attributes"] = {"invalid": attribute}
    write_yaml(root / "extension.yaml", manifest)
    engine = Engine(tmp_path / "workspace", create=True)
    try:
        with pytest.raises(FlowError):
            engine.call("extension.install", {"path": str(root)})
    finally:
        engine.close()


def test_pinned_package_type_uses_filename_and_version(env):
    from flowkit import materials
    engine, tmp_path = env
    draft = tmp_path / 'Pinned question.md'
    draft.write_text('---\n' + dump({'id': 'pinned-question', 'type': 'ontology.plain@0.1.0', 'version': 1}) + '---\n\nQuestion body\n')
    first = engine.call('material.add', {'instance': 'project', 'path': str(draft)})
    assert first['title'] == 'Pinned question'
    header = engine.call('material.get', ref(first))['header']
    assert header == {'id': 'pinned-question', 'type': 'ontology.plain@0.1.0', 'version': 1, 'relations': []}
    draft.write_text('---\n' + dump({'id': 'pinned-question', 'type': 'ontology.plain@0.1.0', 'version': 2, 'based_on': 1}) + '---\n\nUpdated question\n')
    second = engine.call('material.add', {'instance': 'project', 'path': str(draft)})
    assert second['revision'] == 2
    assert engine.call('material.get', ref(second))['header']['version'] == 2
    description = engine.call('material.describe', {'instance': 'project', 'type': 'ontology.plain@0.1.0'})
    assert description['header_schema']['required'] == ['id', 'version', 'type']
    assert description['header_schema']['properties']['type']['const'] == 'ontology.plain@0.1.0'
    assert materials.references(engine.store, [{'id': first['id'], 'version': 1}])[0]['revision'] == 1
    run = engine.call('run.start', {'instance': 'project', 'materials': [{'id': second['id'], 'version': 2}]})
    assert run['input_materials'] == [{'id': second['id'], 'version': 2}]


def test_unknown_pinned_package_type_version_is_rejected(env):
    engine, tmp_path = env
    with pytest.raises(FlowError):
        add(engine, tmp_path, 'ontology.plain@99.0.0')
    with pytest.raises(FlowError):
        engine.call('material.describe', {'instance': 'project', 'type': 'ontology.plain@99.0.0'})
