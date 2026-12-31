import pytest

from flowkit.kernel.errors import KernelError
from flowkit.kernel.extensions.contracts import skill_inputs, skill_outputs
from flowkit.kernel.io import yaml
from flowkit.kernel.schema import parse_contract, validate, with_result_fields

BRIEF = """\
required: [question]
properties:
  question: What to find out
  depth: {type: string, enum: [quick, deep]}
system: {folder: instance.folder, mode: call.mode}
settings: {depth: quick}
"""


def parse(text):
    return parse_contract(yaml.load(text), text)


def code(call, *args):
    with pytest.raises(KernelError) as caught:
        call(*args)
    return caught.value.code


def test_short_form_separates_who_fills_a_field():
    contract = parse(BRIEF)
    assert contract.system == {"folder": "instance.folder", "mode": "call.mode"}
    assert contract.settings == {"depth": "quick"}
    assert contract.text == BRIEF
    assert set(contract.schema["properties"]) == {"question", "depth", "folder", "mode"}
    assert set(contract.caller_schema["properties"]) == {"question", "depth"}
    validate(contract.schema, {"question": "q", "folder": "/x", "mode": "agent"})
    assert code(validate, contract.caller_schema, {"question": "q", "mode": "agent"}) == "schema_validation"


@pytest.mark.parametrize("value", ["text", 0, False, ["a"], {"k": None}])
def test_described_property_accepts_any_nonempty_value(value):
    validate(parse(BRIEF).schema, {"question": value})


@pytest.mark.parametrize("value", [None, "", "  ", [], {}])
def test_described_property_rejects_empty_values(value):
    assert code(validate, parse(BRIEF).schema, {"question": value}) == "schema_validation"


@pytest.mark.parametrize(("text", "expected"), [
    ("properties: {a: text}\nextra: 1", "invalid_contract"),
    ("required: [b]\nproperties: {a: text}", "invalid_contract"),
    ("properties: {a: ''}", "invalid_contract"),
    ("properties: {a: {type: nonsense}}", "invalid_schema"),
    ("system: {a: instance.secret}", "invalid_contract"),
    ("settings: {a: 1}", "invalid_contract"),
    ("properties: {a: text}\nsystem: {a: call.mode}\nsettings: {a: x}", "invalid_contract"),
    ("properties: {a: {type: string}}\nsettings: {a: 1}", "schema_validation"),
    ("type: object\nsettings: {a: 1}", "invalid_contract"),
    ("type: object\n$ref: https://example.org/x", "invalid_schema"),
])
def test_invalid_contracts(text, expected):
    assert code(parse, text) == expected


def test_full_schema_is_kept_as_written():
    text = "type: object\nadditionalProperties: false\nproperties: {a: {type: integer}}\n"
    assert parse(text).schema == yaml.load(text)


def test_result_drops_system_fields_and_allows_the_implicit_ones():
    result = with_result_fields(parse(BRIEF))
    validate(result.schema, {"question": "q", "brief": {"question": "q"}, "assumptions": ["a"], "open_questions": []})
    assert code(validate, result.schema, {"question": "q", "mode": "agent"}) == "schema_validation"
    assert code(validate, result.schema, {"question": "q", "assumptions": "a"}) == "schema_validation"


def test_core_provides_the_default_brief_and_result(core):
    brief = skill_inputs(core, "use-flowkit", core)
    assert brief.schema["required"] == ["task"]
    assert set(brief.caller_schema["properties"]) == {"task", "context", "scope", "criteria"}
    assert brief.system == {"mode": "call.mode"}
    result = skill_outputs(core, "use-flowkit", core)
    assert result.schema["required"] == ["result"]
    assert {"brief", "assumptions", "open_questions"} < set(result.schema["properties"])
