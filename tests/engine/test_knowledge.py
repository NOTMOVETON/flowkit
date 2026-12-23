"""Contract, publication and containment tests for the generic note collection."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
import yaml

from flowkit.engine.knowledge import KNOWLEDGE_TOOLS, knowledge
from flowkit.engine.model import EngineError, Instance, Package, Project
from flowkit.engine.validation import check_schema

EXAMPLE = Path(__file__).resolve().parents[2] / "examples/engine/knowledge-cases.yaml"
CASES = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
OWNER = "lab.reading"
A = "12345678-9abc-4def-b012-0123456789ab"
B = "87654321-0fed-4cba-b123-123456789abc"
BASE = {"instance": OWNER, "id": A, "expected_version": 0, "body": "Evidence."}


@pytest.fixture
def project(tmp_path):
    package = Package("test@1.0.0", tmp_path, {
        "ontology": {
            "types": {"test.trial@1.0.0": {"description": "A test trial."}},
            "relations": {"test.supports@1.0.0": {"description": "Supports another trial."}},
        },
    }, "test-digest")
    return Project(tmp_path, {}, {
        key: Instance(key, package, dict(config)) for key, config in CASES["instances"].items()
    }, {"lab": {}, "lab2": {}})


def save(project, **values):
    return knowledge(project, "author", "notes.save", {**BASE, **values})


def read(project, ref=A, instance=OWNER):
    return knowledge(project, "reader", "notes.read", {"instance": instance, "ref": ref})


def relation(note_id, version=1, name="core.based_on@0.3.0"):
    return {"relation": name, "target": {"kind": "note", "id": note_id, "version": version}}


def test_published_static_cases(project):
    for tool in KNOWLEDGE_TOOLS.values():
        check_schema(tool["inputSchema"])
    for case in CASES["cases"]:
        call = (project, "guide", case["operation"], case["arguments"])
        if "expected_error" in case:
            with pytest.raises(EngineError) as error:
                knowledge(*call)
            assert error.value.code == case["expected_error"]
        else:
            result = knowledge(*call)
            if "expected_refs" in case:
                assert [row["ref"] for row in result["results"]] == case["expected_refs"]
            else:
                assert case["expected"].items() <= result.items()


def test_save_preserves_the_body_links_and_identity_across_editions(project):
    body = "---\n# Source\r\n\n---\n\nA finding with UTF-8. Δ\n"
    first = save(project, body=body, human_accepted=True)
    assert first["mutation"]["status"] == "saved"
    assert first["ref"] == f"{A}@1"
    assert first["instance"] == OWNER
    assert save(project, body=body, human_accepted=True)["mutation"]["status"] == "replayed"
    original = read(project)
    assert original["human_accepted"] is True
    assert original["body"] == body
    assert original["type"] == "core.note@0.3.9"

    custom = "test.trial@1.0.0"
    links = [relation(A, name="test.supports@1.0.0")]
    save(project, id=B, type=custom, relations=links, human_accepted=True)
    update = dict(id=B, body="A corrected report.", expected_version=1)
    assert save(project, **update)["version"] == 2
    assert save(project, **update)["mutation"]["status"] == "replayed"
    new = read(project, B)
    assert new["type"] == custom and new["relations"] == links
    assert "human_accepted" not in new
    assert read(project, f"{B}@1")["human_accepted"] is True
    save(project, id=B, expected_version=2, relations=[])
    assert read(project, B)["relations"] == []
    assert read(project, first["ref"]) == original
    with pytest.raises(EngineError) as stale:
        save(project, **update)
    assert stale.value.code == "version_conflict"
    assert stale.value.details["current_version"] == 3


def test_replay_does_not_inherit_the_wrong_relations(project):
    save(project)
    save(project, id=B)
    save(project, id=B, expected_version=1, relations=[relation(A)])
    with pytest.raises(EngineError) as error:
        save(project, id=B, expected_version=1)
    assert error.value.code == "version_conflict"
    with pytest.raises(EngineError) as invalid:
        save(project, id=B, expected_version=1, relations=[relation(A, version=1.0)])
    assert invalid.value.code == "invalid_ref"
    assert read(project, B)["version"] == 2


def test_concurrent_publications_reconcile_by_the_original_base(project):
    save(project)
    gate = Barrier(4)

    def publish(number):
        gate.wait(timeout=10)
        try:
            return save(project, expected_version=1, body=f"Observation {number}")["version"]
        except EngineError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=4) as executor:
        receipts = list(executor.map(publish, range(4)))
    assert receipts.count(2) == 1
    assert receipts.count("version_conflict") == 3
    assert read(project, f"{A}@1")["body"] == BASE["body"]
    assert read(project)["version"] == 2


def test_no_cross_collection_resolution_or_implicit_note_import(project):
    save(project, instance="lab.trials")
    with pytest.raises(EngineError) as error:
        save(project, id=B, relations=[relation(A)])
    assert error.value.code == "note_not_found"
    with pytest.raises(EngineError):
        read(project, A)
    with pytest.raises(EngineError):
        save(project, relations=[{"relation": "core.about@0.3.0",
                                  "target": {"kind": "instance", "id": "lab.private"}}])
    save(project)
    save(project, expected_version=1, relations=[relation(A)])
    assert read(project)["relations"] == [relation(A)]
    assert read(project, instance="lab.trials")["version"] == 1


@pytest.mark.parametrize("overrides", [
    {"body": " \n\t "}, {"expected_version": True}, {"expected_version": 1.0},
    {"expected_version": -1}, {"human_accepted": "approved"},
    {"instance": "lab.private"}, {"instance": "../outside"}, {"instance": "absent"},
    {"id": "../unexpected"}, {"id": A.upper()}, {"id": A + "\n"},
    {"type": "other.trial@1.0.0"}, {"type": "core.note"},
    {"undeclared": 3}, {"relations": [relation(A, version=1.0)]},
    {"relations": [relation(A), relation(A)]}, {"relations": [relation(A, name="other.ref@1.0.0")]},
    {"relations": [relation(A, version=0)]}, {"relations": [relation(A, version=True)]},
])
def test_bad_publication_creates_no_edition(project, overrides):
    with pytest.raises(EngineError):
        save(project, **overrides)
    assert not (project.root / "notes").exists()


@pytest.mark.parametrize("arguments", [
    {"instance": OWNER, "space": "lab", "query": "x"},
    {"query": "x"}, {"instance": OWNER}, {"instance": OWNER, "semantic_refs": []},
    {"instance": OWNER, "query": "  "}, {"space": "unknown", "query": "x"},
    {"space": "lab", "query": "x", "limit": 1.0},
    {"space": "lab", "query": "x", "limit": 101},
    {"space": "lab", "query": "x", "depth": 9},
    {"space": "lab", "query": "x", "depth": False},
])
def test_search_rejects_invalid_scope_and_unbounded_requests(project, arguments):
    with pytest.raises(EngineError):
        knowledge(project, "guide", "search", arguments)


def test_incompatible_type_cannot_replace_existing_identity(project):
    save(project, type="test.trial@1.0.0")
    with pytest.raises(EngineError) as error:
        save(project, expected_version=1, type="core.note@0.3.9")
    assert error.value.code == "note_type_conflict"
    assert read(project)["type"] == "test.trial@1.0.0"


def test_numeric_version_order_and_missing_history(project):
    for n in range(12):
        save(project, expected_version=n, body=f"edition {n + 1}")
    assert read(project)["version"] == 12
    assert read(project, A + "@2")["body"] == "edition 2"
    folder = project.root / "notes" / OWNER / A
    (folder / "5.md").unlink()
    with pytest.raises(EngineError) as error:
        save(project, expected_version=12)
    assert error.value.code == "invalid_note"
    assert not (folder / "13.md").exists()


@pytest.mark.parametrize("damage", ["wrong-id", "malformed", "bad-version", "extra-header", "empty-body"])
def test_corrupt_metadata_is_never_used_as_a_base(project, damage):
    save(project)
    path = project.root / "notes" / OWNER / A / "1.md"
    raw = path.read_text(encoding="utf-8")
    altered = {
        "wrong-id": raw.replace(A, B),
        "malformed": "plain text without metadata",
        "bad-version": raw.replace("version: 1", "version: 1.0"),
        "extra-header": raw.replace("version: 1", "version: 1\nundeclared: true"),
        "empty-body": raw.removesuffix(BASE["body"]),
    }
    path.write_text(altered[damage], encoding="utf-8")
    with pytest.raises(EngineError):
        read(project)
    with pytest.raises(EngineError):
        save(project, expected_version=1)
    assert not (path.parent / "2.md").exists()


@pytest.mark.parametrize("component", ["notes", f"notes/{OWNER}", f"notes/{OWNER}/{A}", f"notes/{OWNER}/{A}/1.md"])
def test_note_paths_never_follow_symlinks(project, component):
    target = project.root / component
    outside = project.root.parent / (project.root.name + "-outside")
    outside.mkdir()
    target.parent.mkdir(parents=True, exist_ok=True)
    if component.endswith(".md"):
        outside = outside / "secret.md"
        outside.write_text("hidden text", encoding="utf-8")
    target.symlink_to(outside)
    with pytest.raises(EngineError) as error:
        save(project)
    assert error.value.code == "invalid_path"
    with pytest.raises(EngineError):
        read(project)
    if outside.is_dir():
        assert not list(outside.iterdir())
    else:
        assert outside.read_text(encoding="utf-8") == "hidden text"


def test_real_dispatch_keeps_editions_when_collection_is_disabled(example_root):
    from flowkit.engine.api import dispatch
    from flowkit.engine.files import dump_yaml, read_yaml, write_text

    instance = "lab.code"
    args = {**BASE, "instance": instance}
    receipt = dispatch(example_root, "writer", "notes.save", args)
    assert receipt["ok"] and receipt["ref"] == f"{A}@1"
    request = {"instance": instance, "ref": receipt["ref"]}
    current = read_yaml(example_root, "flowkit.yaml")
    config = current["spaces"]["lab"]["instances"]["code"]
    config["notes"] = False
    write_text(example_root, "flowkit.yaml", dump_yaml(current))

    for operation, payload in (("notes.read", request), ("notes.save", args)):
        error = dispatch(example_root, "reader", operation, payload)
        assert not error["ok"] and error["error"]["code"] == "notes_unavailable"
    matches = dispatch(example_root, "reader", "search", {"space": "lab", "query": "evidence"})
    assert matches == {"ok": True, "results": [], "truncated": False}

    config["notes"] = True
    write_text(example_root, "flowkit.yaml", dump_yaml(current))
    restored = dispatch(example_root, "reader", "notes.read", request)
    assert restored["ok"] and restored["body"] == BASE["body"]
    assert restored["ref"] == receipt["ref"]
