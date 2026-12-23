"""Structural declarations of an exact extension release."""

from functools import lru_cache
from pathlib import Path
import re

import yaml

from flowkit.engine.files import load_yaml
from flowkit.engine.model import EngineError, Package
from flowkit.engine.validation import check_schema, validate
from flowkit.runtime.yamlio import Loader

from .common import fields, mapping, name, read_package, string, version


MANIFEST_FIELDS = {
    "format", "id", "version", "process", "entry", "assemblies",
    "skills", "operations", "ontology", "state",
}
SKILL_FIELDS = {
    "description", "inputs", "outputs", "instructions", "use", "operations", "delegation",
}
OPERATION_FIELDS = {"description", "inputs", "outputs", "handler"}
_BREAK = re.compile(r"\r\n|[\r\n\x85\u2028\u2029]")


def _contract_path(package: Package, contract_node: dict) -> tuple[str, ...]:
    """Find the schema at its declared location, including identical peers."""
    if contract_node is package.manifest.get("state"):
        return ("state", "schema")
    for group in ("skills", "operations"):
        for item, declaration in package.manifest.get(group, {}).items():
            for section in ("inputs", "outputs"):
                if contract_node is declaration.get(section):
                    return (group, item, section, "schema")
    raise EngineError("invalid_schema", "Inline schema is not a declared package contract.")


@lru_cache(maxsize=8)
def _compose(source: str) -> yaml.Node:
    try:
        return yaml.compose(source, Loader=Loader)
    except (yaml.YAMLError, RecursionError) as error:
        raise EngineError("invalid_schema", "Cannot locate the declared inline schema.") from error


def _dedent_source(text: str) -> str:
    # Remove the shared indentation without normalizing CRLF or literal content.
    lines = text.splitlines(keepends=True)
    margin = min((len(line) - len(line.lstrip(" ")) for line in lines if line.strip()), default=0)
    return "".join(line[min(margin, len(line) - len(line.lstrip(" "))):] for line in lines)


def _inline_schema_source(package: Package, contract_node: dict) -> str:
    source = read_package(package, "extension.yaml")
    path = _contract_path(package, contract_node)
    node = _compose(source)
    for part in path:
        if not isinstance(node, yaml.MappingNode):
            raise EngineError("invalid_schema", "Cannot locate the declared inline schema.")
        match = next(((key, value) for key, value in node.value if key.value == part), None)
        if match is None:
            raise EngineError("invalid_schema", "Cannot locate the declared inline schema.")
        key, node = match
    if not isinstance(node, yaml.MappingNode):
        raise EngineError("invalid_schema", "Inline schema must be a mapping.")
    if node.flow_style:
        start = node.start_mark.index
        line_start = start - node.start_mark.column
        if not source[line_start:start].strip():
            start = line_start
        end = node.end_mark.index
        newline = _BREAK.search(source, end)
        line_end = newline.start() if newline else len(source)
        if source[end:line_end].lstrip(" ").startswith("#"):
            end = line_end
        return _dedent_source(source[start:end])

    # The mapping's start mark omits indentation and comments before its first member.
    # Start on the line after schema:, so those comments remain in the returned text.
    first_key = node.value[0][0].start_mark
    # An alias may identify a mapping declared earlier under a different key.
    before = min(key.end_mark.index, node.start_mark.index)
    newline = _BREAK.search(source, before, first_key.index)
    start = newline.end() if newline else first_key.index - first_key.column
    end = node.end_mark.index
    line_start = end - node.end_mark.column
    if not source[line_start:end].strip():
        end = line_start
    lines = source[start:end].splitlines(keepends=True)
    last = len(lines)
    # Comments at a sibling's indentation after the mapping belong outside it.
    for index in range(len(lines) - 1, -1, -1):
        content = lines[index].lstrip(" ")
        if content.strip() and not content.startswith("#"):
            break
        if content.startswith("#") and len(lines[index]) - len(content) < first_key.column:
            last = index
    return _dedent_source("".join(lines[:last]))


def _schema_mapping(package: Package, contract_node: dict) -> tuple[dict, str | None]:
    contract = mapping(contract_node, "contract")
    if "schema" not in contract:
        raise EngineError("invalid_schema", "A contract must declare a schema.")
    declaration = contract["schema"]
    if isinstance(declaration, str):
        text = read_package(package, declaration)
        schema = load_yaml(text, source=declaration)
    else:
        schema = mapping(declaration, "contract schema")
        text = None
    check_schema(schema)
    return schema, text


def schema_for(package: Package, contract_node: dict) -> tuple[dict, str]:
    """Read and validate a contract schema with its original YAML text."""
    schema, text = _schema_mapping(package, contract_node)
    if text is None:
        text = _inline_schema_source(package, contract_node)
        try:
            displayed = load_yaml(text)
        except EngineError as error:
            raise EngineError("invalid_schema", "Inline schema source must be self-contained.") from error
        if displayed != schema:
            raise EngineError("invalid_schema", "Inline schema source does not match the declared contract.")
    return schema, text


def _validate_contract(package: Package, contract: object, label: str) -> None:
    schema, _ = _schema_mapping(package, mapping(contract, label))
    if schema.get("type") != "object" or schema.get("additionalProperties") is not False:
        raise EngineError(
            "invalid_schema",
            f"{label} must declare type: object and additionalProperties: false.",
        )


def handler_path(package: Package, operation: str) -> Path:
    """Locate a declared Python handler in the package payload without running it."""
    operations = mapping(package.manifest.get("operations", {}), "operations")
    if operation not in operations:
        raise EngineError("invalid_handler", f"Unknown operation {operation!r} in {package.ref}.")
    declaration = mapping(operations[operation], f"operation {operation}")
    handler = string(declaration.get("handler"), f"operation {operation} handler")
    if Path(handler).suffix != ".py":
        raise EngineError("invalid_handler", f"Operation {operation} handler must be a Python file.")
    read_package(package, handler)
    return package.root / handler


def _validate_ontology(ontology: object, package_id: str) -> None:
    declaration = mapping(ontology, "ontology")
    fields(declaration, {"types", "relations"}, "ontology")
    for group in ("types", "relations"):
        for key, value in mapping(declaration.get(group, {}), f"ontology {group}").items():
            identifier, at, exact_version = key.partition("@")
            namespace, dot, item = identifier.partition(".")
            if not at or not dot:
                raise EngineError("invalid_manifest", f"Invalid ontology definition {key!r}.")
            name(namespace, f"ontology {group} namespace")
            if namespace != package_id:
                raise EngineError("invalid_manifest", f"Definition {key!r} must use namespace {package_id!r}.")
            name(item, f"ontology {group} name")
            version(exact_version, f"ontology {group} version")
            definition = mapping(value, f"ontology {group} {key}")
            fields(definition, {"description"}, key, required=("description",))
            string(definition["description"], f"{key} description")


def validate_manifest(package: Package) -> None:
    """Validate the static manifest before assembling context or invoking handlers."""
    manifest = mapping(package.manifest, "extension manifest")
    fields(manifest, MANIFEST_FIELDS, "extension manifest", required=("format", "id", "version", "process"))
    if type(manifest["format"]) is not int or manifest["format"] != 1:
        raise EngineError("invalid_manifest", "Extension format must be the integer 1.")
    package_id = name(manifest["id"], "package id")
    package_version = version(manifest["version"], "package version")
    if package.ref != f"{package_id}@{package_version}":
        raise EngineError("invalid_manifest", f"Manifest does not describe the selected release {package.ref}.")
    name(manifest["process"], "package process")

    skills = mapping(manifest.get("skills", {}), "skills")
    operations = mapping(manifest.get("operations", {}), "operations")
    if not skills and not operations:
        raise EngineError("invalid_manifest", "Declare at least one skill or operation.")
    overlapping = sorted(skills.keys() & operations.keys())
    if overlapping:
        raise EngineError("invalid_manifest", "Skill and operation names must be distinct.", names=overlapping)
    if "entry" in manifest:
        entry = name(manifest["entry"], "entry skill")
        if entry not in skills:
            raise EngineError("invalid_manifest", f"Entry skill {entry!r} is not declared.")
    if "assemblies" in manifest:
        for assembly, value in mapping(manifest["assemblies"], "assemblies").items():
            name(assembly, "assembly name")
            mapping(value, f"assembly {assembly}")

    for skill, declaration in skills.items():
        name(skill, "skill name")
        label = f"skill {skill}"
        node = mapping(declaration, label)
        fields(node, SKILL_FIELDS, label, required=("description", "inputs", "outputs", "instructions"))
        string(node["description"], f"{label} description")
        _validate_contract(package, node["inputs"], f"{label} inputs")
        _validate_contract(package, node["outputs"], f"{label} outputs")
        mapping(node["instructions"], f"{label} instructions")
        if "use" in node and not isinstance(node["use"], (list, dict)):
            raise EngineError("invalid_manifest", f"{label} use must be a list or mapping.")
        if "operations" in node and not isinstance(node["operations"], list):
            raise EngineError("invalid_manifest", f"{label} operations must be a list.")
        if "delegation" in node:
            delegation = mapping(node["delegation"], f"{label} delegation")
            fields(delegation, {"context"}, f"{label} delegation", required=("context",))
            mapping(delegation["context"], f"{label} delegation context")

    for operation, declaration in operations.items():
        name(operation, "operation name")
        label = f"operation {operation}"
        node = mapping(declaration, label)
        fields(node, OPERATION_FIELDS, label, required=OPERATION_FIELDS)
        string(node["description"], f"{label} description")
        _validate_contract(package, node["inputs"], f"{label} inputs")
        _validate_contract(package, node["outputs"], f"{label} outputs")
        handler_path(package, operation)

    if "ontology" in manifest:
        _validate_ontology(manifest["ontology"], package_id)
    if "state" in manifest:
        state = mapping(manifest["state"], "state")
        fields(state, {"schema"}, "state", required=("schema",))
        schema, _ = _schema_mapping(package, state)
        validate(schema, {}, label="initial state")
