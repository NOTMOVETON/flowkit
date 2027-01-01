import pytest

from flowkit.kernel.errors import KernelError
from flowkit.kernel.extensions.assemblies import used_assemblies
from flowkit.kernel.extensions.checks import load_extension
from flowkit.kernel.extensions.contracts import declared_settings, operation_contract, skill_inputs, skill_outputs
from flowkit.kernel.state.kinds import KINDS

ONE = {"do": {"description": "x", "instructions": "method"}}


def load(folder, core):
    return load_extension(folder, "working", core=core, forms={name: kind.form for name, kind in KINDS.items()})


def test_sample_loads(make_extension, core):
    extension = load(make_extension(), core)
    assert extension.ref == "sample@1.0.0"
    settings = declared_settings(extension, core)
    assert settings["depth"]["investigate"][1] == "normal"


@pytest.mark.parametrize(("changes", "code"), [
    ({"assemblies": {"order": "instructions/none.md", "method": {"text": "m"}}}, "missing_file"),
    ({"assemblies": {"order": ["method"], "method": ["order"]}}, "assembly_cycle"),
    ({"entry": "none"}, "unknown_assembly"),
    ({"entry": "core.none"}, "unknown_assembly"),
    ({"assemblies": {"order": {"state_fields": ["queue"]}, "method": {"text": "m"}}}, "invalid_assembly"),
    ({"types": {"note": {"description": "Own note"}}, "relations": None}, "invalid_manifest"),
    ({"types": {}, "relations": {"about": {"description": "x"}}}, "invalid_manifest"),
    ({"types": {}, "relations": {"r": {"description": "x", "to": ["core.none"]}}}, "invalid_manifest"),
    ({"types": {"t": {"description": "x", "template": "none.md"}}, "relations": None}, "missing_file"),
    ({"requires": {"core": ">=9"}}, "core_incompatible"),
    ({"state": {"q": {"kind": "records", "fields": "contracts/none.yaml"}}}, "missing_file"),
    ({"operations": None, "skills": ONE, "files": {"instructions/method.md": "x" * 10},
      "assemblies": {"order": "instructions/.hidden/x.md", "method": {"text": "m"}}}, "invalid_path"),
])
def test_broken_extensions(make_extension, core, changes, code):
    with pytest.raises(KernelError) as caught:
        load(make_extension(**changes), core)
    assert caught.value.code == code


def test_missing_handler_and_open_contract(make_extension, core):
    folder = make_extension()
    (folder / "scripts/record.py").unlink()
    with pytest.raises(KernelError) as caught:
        load(folder, core)
    assert caught.value.code == "missing_file"
    folder = make_extension(files={"contracts/record.yaml": "type: object\n"})
    with pytest.raises(KernelError) as caught:
        load(folder, core)
    assert caught.value.code == "invalid_contract"


def test_route_may_only_require_inputs_the_caller_can_pass(make_extension, core):
    skills = {"do": {"description": "x", "instructions": "method", "inputs": "contracts/brief.yaml",
                     "use": {"again": {"target": "do", "required_inputs": ["folder"]}}}}
    with pytest.raises(KernelError) as caught:
        load(make_extension(skills=skills), core)
    assert caught.value.code == "invalid_use"


@pytest.mark.parametrize("route", [
    {"target": "check", "instructions": {"state_fields": ["works"]}},
    {"target": "check", "instructions": ["shown"]},
    {"target": "check", "assemble": ["shown"]},
])
def test_a_route_cannot_show_state(make_extension, core, route):
    skills = {"do": {"description": "x", "instructions": "method", "use": {"check": route}},
              "check": {"description": "x", "instructions": ["shown"]}}
    assemblies = {"order": {"text": "o"}, "method": {"text": "m"}, "shown": {"state_fields": ["works"]}}
    with pytest.raises(KernelError) as caught:
        load(make_extension(skills=skills, assemblies=assemblies), core)
    assert caught.value.code == "invalid_assembly" and "do use check" in caught.value.message


RULE = "properties: {path: Path, id: Id, event: Event, edition: {type: integer}, depth: {type: string}%s}\n"


@pytest.mark.parametrize(("contract", "fields"), [
    ("properties: {path: Path, id: Id, event: Event}\n", ["edition"]),
    ("required: [why, path]\n" + RULE % ", why: Reason", ["why"]),
    ("required: [depth]\n" + RULE % "" + "settings: {depth: deep}\n", None),
    ("required: [root]\n" + RULE % "" + "system: {root: project.root}\n", None),
])
def test_the_operation_of_a_rule_has_to_take_what_it_gets(make_extension, core, contract, fields):
    folder = make_extension(files={"contracts/record.yaml": contract}, relations=None,
                            types={"t": {"description": "d", "on_change": {"operation": "record"}}})
    if fields is None:
        assert load(folder, core).operations
        return
    with pytest.raises(KernelError) as caught:
        load(folder, core)
    assert caught.value.code == "invalid_manifest" and caught.value.details["fields"] == fields


def test_migrate_has_to_take_the_versions(make_extension, core):
    with pytest.raises(KernelError) as caught:
        load(make_extension(migrate="record"), core)
    assert caught.value.code == "invalid_manifest" and caught.value.details["fields"] == ["from", "to", "name"]


def test_used_assemblies_follow_references(make_extension, core):
    extension = load(make_extension(assemblies={
        "order": {"text": "o"}, "method": ["part", "core.flowkit"], "part": {"text": "p"}, "unused": {"text": "u"}}),
        core)
    used = used_assemblies(extension, extension.manifest["skills"]["investigate"]["instructions"], core, "x")
    assert used == {"method", "part", "core.flowkit"}


BRIEF = {"description": "x", "inputs": "contracts/brief.yaml"}


@pytest.mark.parametrize(("changes", "where"), [
    ({"skills": {"do": {**BRIEF, "instructions": {"text": "On {{task.topic}}"}}}}, "skill do instructions"),
    ({"skills": {"do": {"description": "x", "instructions": {"text": "On {{task.question}}"}}}}, "skill do"),
    ({"files": {"instructions/method.md": "On {{ task.topic }}"}}, "skill investigate instructions: method"),
    ({"skills": {"do": {**BRIEF, "instructions": "method",
                        "delegation": {"context": {"text": "{{task.topic}}"}}}}}, "skill do delegation"),
    ({"skills": {"do": {**BRIEF, "instructions": "method", "use": {"again": {
        "target": "do", "instructions": {"text": "{{task.topic}}"}}}}}}, "skill do use again instructions"),
    ({"skills": {"do": {**BRIEF, "instructions": {"text": "{{brief.question}}"}}}}, "skill do instructions"),
    ({"entry": {"text": "On {{task.question}}"}}, "entry"),
])
def test_placeholders_must_name_fields_of_the_contract(make_extension, core, changes, where):
    with pytest.raises(KernelError) as caught:
        load(make_extension(**{"operations": None, **changes} if "skills" in changes else changes), core)
    assert caught.value.code == "invalid_template" and caught.value.message.count(where) == 1


def test_placeholders_that_can_be_filled_are_accepted(make_extension, core):
    skills = {"do": {**BRIEF, "instructions": {"text": "{{task.question}} in {{task.folder}}, {{task.depth}}"},
                     "use": {"other": {"target": "ext:other.do", "instructions": {"text": "{{task.unknown-here}}"}},
                             "check": {"target": "check", "instructions": {"text": "{{task.task}}"}}}},
              "check": {"description": "x", "instructions": {"text": "{{task.task}} {{task.context.any}}"}}}
    load(make_extension(operations=None, skills=skills), core)


SHARED = {"do": {"description": "x", "instructions": {"text": "On {{task.task}}"}, "inputs": "core.brief",
                 "outputs": "core.result"}}
OPERATION = {"op": {"description": "x", "inputs": "core.brief", "outputs": "core.result",
                    "handler": "scripts/record.py"}}


def test_contracts_of_core_are_named(make_extension, core):
    extension = load(make_extension(skills=SHARED, operations=OPERATION), core)
    assert skill_inputs(extension, "do", core).text == (core.root / "contracts/brief.yaml").read_text()
    result = (core.root / "contracts/result.yaml").read_text()
    assert skill_outputs(extension, "do", core).text == result
    assert operation_contract(extension, "op", "outputs", core).text == result


@pytest.mark.parametrize("changes", [
    {"skills": {"do": {**SHARED["do"], "inputs": "core.place"}}},
    {"operations": {"op": {**OPERATION["op"], "outputs": "core.place"}}, "skills": SHARED},
])
def test_only_shared_contracts_can_be_named(make_extension, core, changes):
    with pytest.raises(KernelError) as caught:
        load(make_extension(**{"operations": None, **changes}), core)
    assert caught.value.code == "invalid_contract" and caught.value.details["known"] == ["core.brief", "core.result"]


def test_a_file_may_still_be_called_core(make_extension, core):
    skills = {"do": {**SHARED["do"], "inputs": "core.yaml"}}
    load(make_extension(skills=skills, operations=None, files={"core.yaml": "required: [task]\n"
                                                                            "properties: {task: What}\n"}), core)


def test_an_extension_cannot_share_contracts(make_extension, core):
    with pytest.raises(KernelError) as caught:
        load(make_extension(contracts={"brief": "contracts/brief.yaml"}), core)
    assert caught.value.code == "invalid_fields"
