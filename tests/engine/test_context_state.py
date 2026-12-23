"""Verify state projections in context against the published selector examples."""

import re
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from flowkit.engine import services
from flowkit.engine.context import assemble
from flowkit.engine.model import EngineError
from flowkit.engine.packages import install_package, load_project, trust_package, validate_package


EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "engine"
CASES = yaml.safe_load((EXAMPLES / "state-cases.yaml").read_text(encoding="utf-8"))


def _contract(**fields):
    return {"schema": {"type": "object", "additionalProperties": False, "properties": fields}}


def _method(instructions=None, **extra):
    return {
        "description": "Continue work.",
        "instructions": instructions or {"text": "Continue the selected activity."},
        "inputs": _contract(),
        "outputs": _contract(),
        **extra,
    }


def _manifest():
    declaration = deepcopy(CASES["declaration"])
    return {
        "format": 1,
        "id": "progress",
        "version": "1.0.0",
        "process": "work",
        "state": declaration["state"],
        "assemblies": declaration["assemblies"],
        "entry": "welcome",
        "skills": {
            "welcome": _method(declaration["instructions"]),
            "resume": _method({"assemble": ["latest", "latest"]}),
            "delegate": _method(delegation={"context": {"assemble": ["latest"]}}),
            "caller": _method(use=["resume"]),
            "plain": _method(),
        },
        "operations": {
            "save": {
                "description": "Save current progress.",
                "handler": "save.py",
                "inputs": _contract(done={"type": "string"}, draft={"type": "string"}),
                "outputs": _contract(
                    ok={"const": True}, revision={"type": "integer"},
                    mutation={"type": "object", "properties": {
                        "status": {"enum": ["saved", "unchanged", "replayed"]},
                        "original_call": {"type": "string"},
                    }},
                ),
            },
        },
    }


def _write_package(root, manifest):
    source = root / manifest["id"]
    source.mkdir()
    (source / "extension.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    (source / "save.py").write_text(
        "import json, sys\n"
        "request = json.load(sys.stdin)\n"
        "print(json.dumps({'result': {}, 'state': request['inputs']}))\n",
        encoding="utf-8",
    )
    return source


def _project(root, manifest=None, config=None):
    root = root / "workspace"
    root.mkdir()
    manifest = _manifest() if manifest is None else manifest
    source = _write_package(root, manifest)
    install_package(root, source)
    instance = {"package": "progress@1.0.0", **(config or {})}
    project = {"format": 1, "entry": ["first"], "instances": {"first": instance, "second": {"package": "progress@1.0.0"}}}
    (root / "flowkit.yaml").write_text(yaml.safe_dump(project, sort_keys=False), encoding="utf-8")
    return load_project(root)


def _state_blocks(text):
    """Find state projections among fenced YAML contracts and input values."""
    result = []
    for match in re.finditer(r"^(`{3,})yaml\n(.*?)^\1\s*$", text, re.MULTILINE | re.DOTALL):
        data = yaml.safe_load(match.group(2))
        if isinstance(data, dict) and {"instance", "revision", "state"} <= data.keys():
            result.append(data)
    return result


def _grant(project):
    package = project.instances["first"].package
    trust_package(project.root, package.ref, package.digest)


def _save(project, instance, revision, state):
    return services.operation_call(
        project, "writer", instance, "save", state,
        request_id=f"{instance}-{revision}", expected_revision=revision - 1,
    )


def test_published_state_cases(tmp_path):
    project = _project(tmp_path)
    _grant(project)
    for case in CASES["cases"]:
        instance = case["instance"]
        revision = case["revision"]
        before = services.state_read(project, instance)
        if before["revision"] < revision:
            assert _save(project, instance, revision, case["state"])["revision"] == revision
        assert services.state_read(project, instance) == {"revision": revision, "state": case["state"]}

        result = assemble(project, f"{instance}.resume", mode="delegated")
        expected = {"instance": instance, "revision": revision, "state": case["visible"]}
        assert _state_blocks(result.text) == [expected, expected]
        if "draft" in case["state"]:
            assert case["state"]["draft"] not in result.text
        if revision == 2:
            assert "{{ task.question }}" in result.text

        explicit_delegate = assemble(project, f"{instance}.delegate", mode="delegated")
        assert _state_blocks(explicit_delegate.text) == [expected]
        assert _state_blocks(assemble(project, f"{instance}.plain", mode="delegated").text) == []
        brief = assemble(project, f"{instance}.resume", mode="brief")
        assert _state_blocks(brief.text) == []
        for private in CASES["brief_excludes"]:
            assert private not in brief.text


@pytest.mark.parametrize("selector", CASES["invalid_selectors"])
def test_invalid_state_selector_is_rejected_before_fetching(tmp_path, monkeypatch, selector):
    def forbidden(*args, **kwargs):
        pytest.fail("validation fetched instance state")

    monkeypatch.setattr(services, "state_read", forbidden)
    manifest = _manifest()
    manifest["assemblies"]["latest"] = selector
    with pytest.raises(EngineError, match="(?i)state|selector"):
        _project(tmp_path, manifest)


def test_no_state_reads_during_validation_or_public_contracts(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("a package check or public contract fetched state")

    monkeypatch.setattr(services, "state_read", forbidden)
    project = _project(tmp_path)
    validate_package(project.root / "progress")
    for address in ("first.resume", "first.caller.resume", "first.save"):
        assert _state_blocks(assemble(project, address, mode="brief").text) == []
    # The caller method has no selector of its own. Its nested use is only a contract.
    assert _state_blocks(assemble(project, "first.caller", mode="delegated").text) == []


@pytest.mark.parametrize("location", ["skill-inputs", "skill-outputs", "operation-inputs", "operation-outputs", "package-caller", "instance-caller"])
def test_state_selector_rejected_in_contract_explanations_and_caller_guidance(tmp_path, monkeypatch, location):
    def forbidden(*args, **kwargs):
        pytest.fail("validation fetched private state")

    monkeypatch.setattr(services, "state_read", forbidden)
    manifest = _manifest()
    config = None
    if location.startswith("skill-"):
        field = location.removeprefix("skill-")
        manifest["skills"]["plain"][field]["assemble"] = ["latest"]
    elif location.startswith("operation-"):
        field = location.removeprefix("operation-")
        manifest["operations"]["save"][field]["assemble"] = ["latest"]
    elif location == "package-caller":
        manifest["skills"]["caller"]["use"] = {"resume": {"target": "resume", "assemble": ["latest"]}}
    else:
        config = {
            "use": {"review": {"target": "second.resume", "assemble": ["latest"]}},
            "instructions": {"caller": {"append": ["use.review"]}},
        }
    with pytest.raises(EngineError, match="(?i)state|selector"):
        _project(tmp_path, manifest, config)


def test_state_selector_needs_a_declared_schema(tmp_path):
    manifest = _manifest()
    del manifest["state"]
    with pytest.raises(EngineError, match="(?i)state|selector"):
        _project(tmp_path, manifest)


def test_cross_instance_core_selector_is_rejected(tmp_path):
    core = _manifest()
    core["id"] = "core"
    install_package(tmp_path, _write_package(tmp_path, core))
    progress = _manifest()
    progress["skills"]["plain"]["instructions"] = {"assemble": ["core.latest"]}
    install_package(tmp_path, _write_package(tmp_path, progress))
    config = {
        "format": 1, "entry": ["first"], "instances": {
            "first": {"package": "progress@1.0.0"}, "core": {"package": "core@1.0.0"},
        },
    }
    (tmp_path / "flowkit.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    with pytest.raises(EngineError, match="(?i)state|selector"):
        load_project(tmp_path)


def test_one_snapshot_per_instance_and_response(tmp_path, monkeypatch):
    project = _project(tmp_path)
    calls = []

    def read(project, instance):
        calls.append(instance)
        return {"revision": len(calls), "state": {"done": f"snapshot-{len(calls)}", "draft": "private"}}

    monkeypatch.setattr(services, "state_read", read)
    result = assemble(project, "first.resume")
    expected = {"instance": "first", "revision": 1, "state": {"done": "snapshot-1"}}
    assert calls == ["first"]
    assert _state_blocks(result.text) == [expected, expected, expected]
    assert "private" not in result.text

    # A new response reads the current state rather than retaining a process-wide cache.
    result = assemble(project, "second.resume", mode="delegated")
    expected = {"instance": "second", "revision": 2, "state": {"done": "snapshot-2"}}
    assert calls == ["first", "second"]
    assert _state_blocks(result.text) == [expected, expected]


def test_changed_entry_revision_is_redelivered_after_acknowledgement_and_restart(tmp_path):
    project = _project(tmp_path)
    _grant(project)
    store = services.SessionStore(project.root)
    owner = "reader"

    first = assemble(project, "first.plain", received=store.received(owner))
    assert _state_blocks(first.text) == [{"instance": "first", "revision": 0, "state": {}}]
    store.acknowledge(owner, store.prepare(owner, first.delivered))
    assert _state_blocks(assemble(project, "first.plain", received=store.received(owner)).text) == []

    # A persisted revision reissues the entry state even if selected data is unchanged.
    _save(project, "first", 1, {"done": "Verified", "draft": "First private draft"})
    project = load_project(project.root)
    store = services.SessionStore(project.root)
    changed = assemble(project, "first.plain", received=store.received(owner))
    assert _state_blocks(changed.text) == [{"instance": "first", "revision": 1, "state": {"done": "Verified"}}]
    assert "First private draft" not in changed.text
    store.acknowledge(owner, store.prepare(owner, changed.delivered))

    _save(project, "first", 2, {"done": "Verified", "draft": "Second private draft"})
    project = load_project(project.root)
    store = services.SessionStore(project.root)
    revised = assemble(project, "first.plain", received=store.received(owner))
    assert _state_blocks(revised.text) == [{"instance": "first", "revision": 2, "state": {"done": "Verified"}}]
    assert "Second private draft" not in revised.text
    store.acknowledge(owner, store.prepare(owner, revised.delivered))
    assert _state_blocks(assemble(project, "first.plain", received=store.received(owner)).text) == []
