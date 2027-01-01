from copy import deepcopy

import pytest

from flowkit.kernel.errors import KernelError
from flowkit.kernel.extensions.manifest import parse_external, parse_manifest, satisfies, secret_variable
from flowkit.kernel.state.kinds import KINDS

FORMS = {name: kind.form for name, kind in KINDS.items()}
MINIMAL = {"format": 2, "id": "tiny", "version": "0.1.0", "description": "Tiny",
           "skills": {"do": {"description": "Do it", "instructions": "do.md"}}}
OPERATION = {"description": "x", "inputs": "a.yaml", "outputs": "a.yaml", "handler": "a.py"}


def manifest(**changes):
    return {**deepcopy(MINIMAL), **changes}


def skill(**changes):
    return {"do": {**MINIMAL["skills"]["do"], **changes}}


def asking(secrets):
    """An operation that uses all the given secrets."""
    return {"secrets": secrets, "operations": {"op": {**OPERATION, "secrets": list(secrets)}}}


def test_smallest_manifest_gets_defaults():
    parsed = parse_manifest(MINIMAL, FORMS)
    assert parsed["skills"]["do"] == {"description": "Do it", "instructions": {"file": "do.md"}, "use": {},
                                      "operations": []}
    assert parsed["state"] == parsed["layout"] == parsed["types"] == {}
    assert "initialize" not in parsed


def test_process_is_ignored():
    assert parse_manifest(manifest(process="research"), FORMS) == parse_manifest(MINIMAL, FORMS)


def test_input_is_not_changed():
    source = manifest(operations={"op": OPERATION}, skills=skill(use=["do"]))
    before = deepcopy(source)
    parse_manifest(source, FORMS)
    assert source == before


def test_shorthand_forms():
    parsed = parse_manifest(manifest(
        assemblies={"a": "a.md", "b": ["a"], "c": {"assemble": "local", "local": {"text": "t"}}}, entry="a",
        skills=skill(instructions=["a", "core.flowkit"], use=["do"], delegation={"context": "b"})), FORMS)
    assert parsed["assemblies"] == {"a": {"file": "a.md"}, "b": {"assemble": ["a"]},
                                    "c": {"assemble": ["local"], "local": {"text": "t"}}}
    assert parsed["entry"] == {"assemble": ["a"]}
    node = parsed["skills"]["do"]
    assert node["instructions"] == {"assemble": ["a", "core.flowkit"]}
    assert node["use"] == {"do": {"target": "do", "required_inputs": []}}
    assert node["delegation"] == {"context": {"assemble": ["b"]}}


def test_operations_state_and_definitions():
    parsed = parse_manifest(manifest(
        operations={"op": OPERATION}, migrate="op",
        skills={**skill(operations=["op"]), "initialize": MINIMAL["skills"]["do"]},
        types={"report": {"description": "r", "on_change": {"operation": "op"}}},
        relations={"supports": {"description": "s", "from": ["core.note", "tiny.report"], "to": ["report"]}},
        state={"works": "core.works", "queue": {"kind": "records", "fields": "q.yaml"},
               "plan": {"kind": "document", "schema": "p.yaml", "file": "p/plan.yaml"}}), FORMS)
    assert parsed["operations"]["op"]["timeout"] == 10
    assert parsed["initialize"] == "initialize" and parsed["migrate"] == "op"
    assert parsed["relations"]["supports"]["from"] == ["core.note", "report"]
    assert parsed["state"]["works"] == {"kind": "works", "include": "core.works", "file": "works.yaml"}
    assert parsed["state"]["queue"]["file"] == "queue.yaml"


@pytest.mark.parametrize(("changes", "code"), [
    ({"format": 1}, "invalid_manifest"),
    ({"format": True}, "invalid_manifest"),
    ({"id": "Bad"}, "invalid_name"),
    ({"version": "1.0"}, "invalid_version"),
    ({"ontology": {}}, "invalid_fields"),
    ({"skills": {}}, "invalid_manifest"),
    ({"description": ""}, "invalid_value"),
    ({"requires": {"other": ">=1"}}, "invalid_fields"),
    ({"requires": {"core": "~1"}}, "invalid_version"),
    ({"skills": {"do": {"description": "x"}}}, "invalid_fields"),
    ({"skills": skill(instructions="Just do it")}, "invalid_assembly"),
    ({"skills": skill(instructions={"file": "a.md", "text": "t"})}, "invalid_assembly"),
    ({"skills": skill(instructions=[{"assemble": ["a"]}])}, "invalid_assembly"),
    ({"entry": ["a", ["b"]]}, "invalid_assembly"),
    ({"skills": skill(operations=["none"])}, "invalid_manifest"),
    ({"skills": skill(use={"x": "missing"})}, "invalid_use"),
    ({"skills": skill(use={"x": "ext:bad"})}, "invalid_address"),
    ({"operations": {"op": {**OPERATION, "handler": "a.sh"}}}, "invalid_handler"),
    ({"operations": {"op": {**OPERATION, "timeout": 301}}}, "invalid_value"),
    ({"operations": {"do": OPERATION}}, "invalid_manifest"),
    ({"types": {"t": {"description": "d", "on_change": "shout"}}}, "invalid_value"),
    ({"types": {"t": {"description": "d", "on_change": {"operation": "none"}}}}, "invalid_manifest"),
    ({"relations": {"r": {"description": "d", "to": ["other.type"]}}}, "invalid_manifest"),
    ({"relations": {"r": {"description": "d", "to": ["missing"]}}}, "invalid_manifest"),
    ({"layout": {"../out": "x"}}, "invalid_path"),
    ({"state": {"works": {"kind": "works"}}}, "invalid_manifest"),
    ({"state": {"x": {"kind": "table"}}}, "invalid_manifest"),
    ({"state": {"x": {"kind": "records"}}}, "invalid_fields"),
    ({"state": {"works": "core.works", "x": {"kind": "records", "fields": "f.yaml", "file": "works.yaml"}}},
     "invalid_manifest"),
    ({"migrate": "none"}, "invalid_manifest"),
    ({"operations": {"op": {**OPERATION, "secrets": ["key"]}}}, "invalid_manifest"),
    ({"secrets": {"key": {"description": "K"}}}, "invalid_manifest"),
    (asking({"key": {}}), "invalid_fields"),
    (asking({"key": {"description": "K", "as": "text"}}), "invalid_value"),
    (asking({"key": {"description": "K", "required": "no"}}), "invalid_value"),
    (asking({"Key": {"description": "K"}}), "invalid_name"),
    (asking({"a": {"description": "K", "as": "file"}, "a-file": {"description": "K"}}), "invalid_manifest"),
    ({**asking({"key": {"description": "K"}}), "migrate": "op"}, "invalid_manifest"),
    ({"initialize": "none"}, "invalid_manifest"),
])
def test_rejected_manifests(changes, code):
    with pytest.raises(KernelError) as caught:
        parse_manifest(manifest(**changes), FORMS)
    assert caught.value.code == code


def test_secrets_get_their_defaults():
    parsed = parse_manifest(manifest(**asking({"api-key": {"description": "K"}, "login": {
        "description": "L", "as": "file", "required": False}})), FORMS)
    assert parsed["secrets"] == {"api-key": {"description": "K", "as": "value", "required": True},
                                 "login": {"description": "L", "as": "file", "required": False}}
    assert secret_variable("api-key", "value") == "FLOWKIT_SECRET_API_KEY"
    assert secret_variable("login", "file") == "FLOWKIT_SECRET_LOGIN_FILE"


@pytest.mark.parametrize("key", ["format", "id", "version", "description", "skills"])
def test_required_keys(key):
    with pytest.raises(KernelError):
        parse_manifest({name: value for name, value in MINIMAL.items() if name != key}, FORMS)


@pytest.mark.parametrize(("release", "requirement", "expected"), [
    ("1.0.0", ">=1.0", True), ("1.10.0", ">=1.9", True), ("2.0.0", ">=1.0, <2", False), ("1.2.3", "==1.2.3", True),
    ("1.0.0", ">1", False), ("1.0.0", "<=1.0.0", True),
])
def test_requirements(release, requirement, expected):
    assert satisfies(release, requirement) is expected


def test_external_targets():
    assert parse_external("ext:research.investigate") == ("research", "investigate")
    assert parse_external("research.investigate") is None


@pytest.mark.parametrize("address", ["", "  ", 42, "first\nsecond", "line\n"])
def test_feedback_contact_must_be_one_nonempty_line(project, make_extension, address):
    folder = make_extension(feedback=address)
    error = project.fails("validate", "invalid_value", folder=str(folder))
    assert error["details"]["field"] == "feedback"
