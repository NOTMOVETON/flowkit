from pathlib import Path

import pytest

from flowkit.engine.files import dump_yaml, load_yaml
from flowkit.engine.model import EngineError, Package
from flowkit.engine.packages.manifest import handler_path, schema_for, validate_manifest


MANIFEST = """\
format: 1
id: practice
version: 1.0.0
process: study
entry: review
skills:
  review:
    description: Review an observation.
    inputs:
      schema:
        # Original input schema comment
        type: object
        additionalProperties: false
        properties: {finding: {type: string}}
      assemble: [guide]
    instructions: {text: Review the observation.}
    outputs:
      schema:
        # Different comment on an otherwise identical mapping
        type: object
        additionalProperties: false
        properties: {finding: {type: string}}
operations:
  report:
    description: Record a finding.
    inputs:
      schema: {type: object, additionalProperties: false}
    outputs:
      schema: contracts/report.yaml
    handler: src/report.py
ontology:
  types:
    practice.finding@0.1.0: {description: A finding.}
  relations:
    practice.based_on@0.1.0: {description: A supporting observation.}
state:
  schema: {type: object, additionalProperties: false}
"""

EXTERNAL_SCHEMA = "# External schema comment\ntype: object\nadditionalProperties: false\n"


def _package(tmp_path: Path, manifest: str = MANIFEST) -> Package:
    (tmp_path / "extension.yaml").write_text(manifest, encoding="utf-8")
    (tmp_path / "contracts").mkdir(exist_ok=True)
    (tmp_path / "contracts/report.yaml").write_text(EXTERNAL_SCHEMA, encoding="utf-8")
    (tmp_path / "src").mkdir(exist_ok=True)
    (tmp_path / "src/report.py").write_text("raise RuntimeError('must never run')\n", encoding="utf-8")
    return Package("practice@1.0.0", tmp_path, load_yaml(manifest), "digest")


def test_contract_schema_text_keeps_comments_and_original_location(tmp_path):
    package = _package(tmp_path)
    validate_manifest(package)
    skill = package.manifest["skills"]["review"]
    input_schema, input_text = schema_for(package, skill["inputs"])
    output_schema, output_text = schema_for(package, skill["outputs"])
    assert input_schema == output_schema
    assert input_text == (
        "# Original input schema comment\n"
        "type: object\n"
        "additionalProperties: false\n"
        "properties: {finding: {type: string}}\n"
    )
    assert "# Different comment on an otherwise identical mapping" in output_text
    assert load_yaml(output_text) == output_schema

    operation = package.manifest["operations"]["report"]
    assert schema_for(package, operation["inputs"])[1] == "{type: object, additionalProperties: false}"
    assert schema_for(package, operation["outputs"]) == (load_yaml(EXTERNAL_SCHEMA), EXTERNAL_SCHEMA)
    assert handler_path(package, "report") == tmp_path / "src/report.py"


@pytest.mark.parametrize(
    ("replacement", "code"),
    [
        (("format: 1", "format: true"), "invalid_manifest"),
        (("version: 1.0.0", "version: latest"), "invalid_version"),
        (("process: study", "process: [study]"), "invalid_name"),
        (("entry: review", "entry: missing"), "invalid_manifest"),
        (("entry: review", "entry: review\nunexpected: true"), "invalid_fields"),
        (("description: Review an observation.", "description: ''"), "invalid_value"),
        (("additionalProperties: false", "additionalProperties: true"), "invalid_schema"),
        (("practice.finding@0.1.0", "other.finding@0.1.0"), "invalid_manifest"),
        (("practice.finding@0.1.0", "practice.finding@latest"), "invalid_version"),
        (("handler: src/report.py", "handler: src/report.txt"), "invalid_handler"),
        (("handler: src/report.py", "handler: ../report.py"), "invalid_path"),
        (("handler: src/report.py", "handler: src/missing.py"), "missing_file"),
        (("schema: contracts/report.yaml", "schema: contracts/missing.yaml"), "missing_file"),
    ],
)
def test_manifest_rejects_invalid_declarations(tmp_path, replacement, code):
    package = _package(tmp_path, MANIFEST.replace(*replacement, 1))
    with pytest.raises(EngineError) as error:
        validate_manifest(package)
    assert error.value.code == code


def test_requires_state_schema_to_accept_empty_initial_state(tmp_path):
    manifest = load_yaml(MANIFEST)
    manifest["state"]["schema"]["required"] = ["finding"]
    with pytest.raises(EngineError):
        validate_manifest(_package(tmp_path, dump_yaml(manifest)))


def test_handler_symlink_is_rejected_without_execution(tmp_path):
    package = _package(tmp_path)
    (tmp_path / "src/report.py").unlink()
    (tmp_path / "src/report.py").symlink_to(tmp_path / "extension.yaml")
    with pytest.raises(EngineError) as error:
        handler_path(package, "report")
    assert error.value.code == "invalid_path"


def test_inline_schema_preserves_crlf_and_ignores_sibling_indent(tmp_path):
    manifest = MANIFEST.replace("        type: object\n", "        type: object\n\n", 1).replace("\n", "\r\n")
    package = _package(tmp_path, manifest)
    contract = package.manifest["skills"]["review"]["inputs"]
    schema, text = schema_for(package, contract)
    assert text == (
        "# Original input schema comment\r\n"
        "type: object\r\n\r\n"
        "additionalProperties: false\r\n"
        "properties: {finding: {type: string}}\r\n"
    )
    assert load_yaml(text) == schema


def test_aliased_schema_reads_its_declared_mapping(tmp_path):
    manifest = MANIFEST.replace("      schema:\n        # Original", "      schema: &shared\n        # Original", 1)
    manifest = manifest.replace(
        "      schema:\n        # Different comment on an otherwise identical mapping\n"
        "        type: object\n        additionalProperties: false\n"
        "        properties: {finding: {type: string}}\n",
        "      schema: *shared\n",
    )
    package = _package(tmp_path, manifest)
    validate_manifest(package)
    contracts = package.manifest["skills"]["review"]
    assert schema_for(package, contracts["inputs"]) == schema_for(package, contracts["outputs"])


def test_inline_schema_with_external_alias_reports_source_error(tmp_path):
    manifest = MANIFEST.replace("finding: {type: string}", "finding: &field {type: string}", 1)
    manifest = manifest.replace("properties: {finding: {type: string}}", "properties: {finding: *field}", 1)
    package = _package(tmp_path, manifest)
    with pytest.raises(EngineError, match="self-contained") as error:
        schema_for(package, package.manifest["skills"]["review"]["outputs"])
    assert error.value.code == "invalid_schema"


def test_operation_and_skill_names_cannot_collide(tmp_path):
    manifest = load_yaml(MANIFEST)
    manifest["operations"]["review"] = manifest["operations"].pop("report")
    with pytest.raises(EngineError, match="must be distinct"):
        validate_manifest(_package(tmp_path, dump_yaml(manifest)))


def test_operation_only_release_needs_no_entry_skill(tmp_path):
    manifest = load_yaml(MANIFEST)
    del manifest["skills"]
    del manifest["entry"]
    validate_manifest(_package(tmp_path, dump_yaml(manifest)))


def test_structural_validation_uses_the_loaded_inline_schema(tmp_path):
    manifest = load_yaml(MANIFEST)
    del manifest["operations"]
    package = Package("practice@1.0.0", tmp_path, manifest, "digest")
    validate_manifest(package)


def test_inline_schema_excludes_outer_comment_and_preserves_flow_comment(tmp_path):
    manifest = MANIFEST.replace("      assemble: [guide]", "      # Outside schema\n      assemble: [guide]")
    manifest = manifest.replace(
        "schema: {type: object, additionalProperties: false}",
        "schema: {type: object, additionalProperties: false}  # Flow schema",
        1,
    )
    package = _package(tmp_path, manifest)
    skill = package.manifest["skills"]["review"]
    operation = package.manifest["operations"]["report"]
    _, inline_text = schema_for(package, skill["inputs"])
    assert inline_text.startswith("# Original input schema comment\ntype: object\n")
    assert "Outside schema" not in inline_text
    _, flow_text = schema_for(package, operation["inputs"])
    assert flow_text == "{type: object, additionalProperties: false}  # Flow schema"


@pytest.mark.parametrize("line_break", ["\n", "\r", "\r\n", "\x85", "\u2028", "\u2029"])
def test_source_extraction_recognizes_yaml_line_breaks(tmp_path, line_break):
    package = _package(tmp_path, MANIFEST.replace("\n", line_break))
    schema, text = schema_for(package, package.manifest["skills"]["review"]["inputs"])
    assert text.startswith("# Original input schema comment" + line_break)
    assert load_yaml(text) == schema


@pytest.mark.parametrize("target", ["operation", "state"])
def test_install_rejects_non_self_contained_handler_contract(tmp_path, target):
    from flowkit.engine.packages import install_package, list_packages

    source = tmp_path / "source"
    source.mkdir()
    manifest = MANIFEST.replace("finding: {type: string}", "finding: &field {type: string}", 1)
    reference = "{type: object, additionalProperties: false, properties: {finding: *field}}"
    if target == "operation":
        manifest = manifest.replace("schema: contracts/report.yaml", "schema: " + reference)
    else:
        manifest = manifest.replace("state:\n  schema: {type: object, additionalProperties: false}",
                                    "state:\n  schema: " + reference)
    _package(source, manifest)
    with pytest.raises(EngineError, match="self-contained"):
        install_package(tmp_path, source)
    assert not list_packages(tmp_path)
