"""Check offline schemas and diagnostics used by every transport."""

import pytest

from flowkit.engine.model import EngineError
from flowkit.engine.validation import check_schema, json_text, validate


@pytest.mark.parametrize("data", [{2: 3}, (1, 2), {1}, float("inf"), float("nan"), "\ud800", object()])
def test_finite_json_values(data):
    with pytest.raises(EngineError) as exc:
        json_text(data)
    assert exc.value.code == "invalid_value"


@pytest.mark.parametrize("schema", [
    None, True, {"type": "missing"}, {"$schema": "http://json-schema.org/draft-07/schema#"},
    {"$ref": "https://example.invalid/anything"}, {"$ref": "file.yaml#/$defs/name"},
    {"$ref": "#/absent"}, {"$ref": "#/default", "default": {"type": "bad"}},
    {"$ref": "#/description", "description": "literal"},
    {"$defs": {"x": {"$ref": "external.yaml"}}}, {"pattern": "[invalid"},
])
def test_bad_schemas_never_resolve_remote_or_arbitrary_annotations(schema):
    with pytest.raises(EngineError) as exc:
        check_schema(schema)
    assert exc.value.code == "invalid_schema"


def test_local_recursion_is_accepted_and_errors_have_escaped_pointers():
    schema = {"type": "object", "properties": {
        "name/key~": {"$ref": "#name"},
        "child": {"$ref": "#"},
    }, "$defs": {"name": {"$anchor": "name", "type": "string"}}}
    validate(schema, {"child": {"name/key~": "example"}})
    with pytest.raises(EngineError) as error:
        validate(schema, {"child": {"name/key~": 2}}, label="input")
    assert error.value.code == "schema_validation"
    assert error.value.details["pointer"] == "/child/name~1key~0"
    assert error.value.details["constraint"] == "type"


def test_cache_does_not_depend_on_the_identity_of_a_mutable_declaration():
    schema = {"type": "string"}
    validate(schema, "one")
    schema["type"] = "integer"
    with pytest.raises(EngineError):
        validate(schema, "two")
    validate(schema, 2)
    with pytest.raises(EngineError) as failure:
        validate({"$ref": "#"}, {})
    assert failure.value.code == "invalid_schema"
