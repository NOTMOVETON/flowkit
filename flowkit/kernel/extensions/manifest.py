"""The extension manifest: format 2, its shorthand forms and defaults.

Everything here looks only at the manifest itself. Files, contracts and references into Core
are checked by :mod:`flowkit.kernel.extensions.checks`.
"""

from __future__ import annotations

import operator
import re
from types import MappingProxyType
from typing import Any, Callable, Mapping

from ..errors import KernelError
from ..fields import (
    distinct_names, fields, is_name, mapping, name, on_change, sequence, string, version, version_key,
)
from ..io.paths import relative_path
from .assemblies import parse_section
from .model import CORE_ID

FORMAT = 2
DEFAULT_TIMEOUT = 10
MAX_TIMEOUT = 300
WORKS_PART = "core.works"
# Contract field of each state kind that FlowKit comes with; the behaviour of kinds belongs to flowkit.kernel.state.
STATE_CONTRACTS: Mapping[str, str | None] = MappingProxyType(
    {"works": None, "records": "fields", "document": "schema"})

_KEYS = ("format", "id", "version", "description", "requires", "entry", "assemblies", "skills", "operations",
         "types", "relations", "layout", "state", "migrate", "initialize")
# Contracts that other extensions may name as core.<name>.
_CORE_KEYS = ("contracts",)
_SKILL_KEYS = ("description", "inputs", "outputs", "instructions", "use", "operations", "delegation")
_OPERATION_KEYS = ("description", "inputs", "outputs", "handler")
_ROUTE_KEYS = ("target", "instructions", "required_inputs", "assemble")
_COMPARISONS: Mapping[str, Callable[[Any, Any], bool]] = MappingProxyType({
    ">=": operator.ge, "<=": operator.le, "==": operator.eq, ">": operator.gt, "<": operator.lt})
_REQUIREMENT = re.compile(r"\s*(>=|<=|==|>|<)\s*(\d+(?:\.\d+){0,2})\s*")


def _requirements(value: object, label: str) -> list[tuple[Callable[[Any, Any], bool], tuple[int, ...]]]:
    parts = []
    for item in string(value, label).split(","):
        match = _REQUIREMENT.fullmatch(item)
        if match is None:
            raise KernelError("invalid_version", f"Use comparisons such as '>=1.0,<2' in {label}.", field=label)
        numbers = version_key(match[2])
        parts.append((_COMPARISONS[match[1]], numbers + (0,) * (3 - len(numbers))))
    return parts


def satisfies(release: str, requirement: str) -> bool:
    """Tell whether an exact version meets every comma-joined comparison."""
    return all(compare(version_key(release), wanted)
               for compare, wanted in _requirements(requirement, "version requirement"))


def parse_external(target: object) -> tuple[str, str] | None:
    """Split ``ext:<id>.<skill>``; return ``None`` for any other text."""
    if not isinstance(target, str) or not target.startswith("ext:"):
        return None
    identifier, _, skill = target[4:].partition(".")
    if not is_name(identifier) or not all(is_name(part) for part in skill.split(".")):
        raise KernelError("invalid_address", f"Expected ext:<extension>.<skill>, not {target!r}.", address=target)
    return identifier, skill


def _routes(value: object, label: str) -> dict[str, dict]:
    if isinstance(value, list):
        value = {alias: {} for alias in distinct_names(value, label)}
    routes = {}
    for alias, declared in mapping(value, label).items():
        where = f"{label} {name(alias, label)}"
        route: dict[str, Any] = {"target": declared} if isinstance(declared, str) else dict(mapping(declared, where))
        fields(route, _ROUTE_KEYS, where)
        target = route.setdefault("target", alias)
        if parse_external(target) is None:
            name(target, f"{where} target")
        if "instructions" in route:
            route["instructions"] = parse_section(route["instructions"], f"{where} instructions")
        if "assemble" in route:
            route["assemble"] = parse_section({"assemble": route["assemble"]}, where)["assemble"]
        required = sequence(route.setdefault("required_inputs", []), f"{where} required_inputs")
        if any(not isinstance(item, str) for item in required) or len(set(required)) != len(required):
            raise KernelError("invalid_use", f"required_inputs must list different fields in {where}.", field=where)
        routes[alias] = route
    return routes


def _skill(value: object, label: str) -> dict[str, Any]:
    node = fields(dict(mapping(value, label)), _SKILL_KEYS, label, required=("description", "instructions"))
    string(node["description"], f"{label} description")
    for key in ("inputs", "outputs"):
        if key in node:
            string(node[key], f"{label} {key}")
    node["instructions"] = parse_section(node["instructions"], f"{label} instructions")
    node["use"] = _routes(node.get("use"), f"{label} use")
    node["operations"] = distinct_names(node.get("operations"), f"{label} operations")
    if "delegation" in node:
        delegation = fields(mapping(node["delegation"], f"{label} delegation"), ("context",), f"{label} delegation",
                            required=("context",))
        node["delegation"] = {"context": parse_section(delegation["context"], f"{label} delegation context")}
    return node


def _operation(value: object, label: str) -> dict[str, Any]:
    node = fields(dict(mapping(value, label)), (*_OPERATION_KEYS, "timeout"), label, required=_OPERATION_KEYS)
    for key in _OPERATION_KEYS:
        string(node[key], f"{label} {key}")
    if not node["handler"].endswith(".py"):
        raise KernelError("invalid_handler", f"The handler of {label} must be a .py file.", field=label)
    timeout = node.setdefault("timeout", DEFAULT_TIMEOUT)
    if type(timeout) is not int or not 1 <= timeout <= MAX_TIMEOUT:
        raise KernelError("invalid_value", f"timeout of {label} must be 1 to {MAX_TIMEOUT} seconds.", field=label)
    return node


def parse_note_type(value: object, label: str) -> dict[str, Any]:
    """Check one note type declared by an extension or an instance."""
    node = fields(dict(mapping(value, label)), ("description", "when", "template", "on_change"), label,
                  required=("description",))
    for key in ("description", "when", "template"):
        if key in node:
            string(node[key], f"{label} {key}")
    if "on_change" in node:
        node["on_change"] = on_change(node["on_change"], f"{label} on_change")
    return node


def _type_reference(value: object, extension_id: str, types: Mapping[str, Any], label: str) -> str:
    owner, dot, item = value.partition(".") if isinstance(value, str) else ("", "", "")
    if not dot:
        owner, item = extension_id, owner
    if not is_name(item) or owner not in {extension_id, CORE_ID} or (owner == extension_id and item not in types):
        raise KernelError("invalid_manifest", f"Unknown note type {value!r} in {label}. Use an own type or core.*.",
                          field=label)
    return item if owner == extension_id else f"{owner}.{item}"


def _relation(value: object, extension_id: str, types: Mapping[str, Any], label: str) -> dict[str, Any]:
    node = fields(dict(mapping(value, label)), ("description", "from", "to"), label, required=("description",))
    string(node["description"], f"{label} description")
    for key in ("from", "to"):
        if key in node:
            node[key] = [_type_reference(item, extension_id, types, f"{label} {key}")
                         for item in sequence(node[key], f"{label} {key}")]
    return node


def _included_works(value: object, label: str) -> dict[str, Any]:
    """Read ``core.works`` or ``{include: core.works, fields: {name: description}}``."""
    declared = {"include": value} if isinstance(value, str) else mapping(value, label)
    fields(declared, ("include", "fields"), label, required=("include",))
    if declared["include"] != WORKS_PART:
        raise KernelError("invalid_manifest", f"{label} can only include {WORKS_PART}.", field=label)
    extra = {name(key, f"{label} field"): string(about, f"{label} field {key}")
             for key, about in mapping(declared.get("fields"), f"{label} fields").items()}
    return {"kind": "works", "include": WORKS_PART, **({"fields": extra} if extra else {})}


def _state(value: object, extension_id: str, contracts: Mapping[str, str | None]) -> dict[str, dict]:
    parts: dict[str, dict] = {}
    files: dict[str, str] = {}
    for part, declared in mapping(value, "state").items():
        label = f"state part {name(part, 'state part')}"
        includes = declared == WORKS_PART or (isinstance(declared, dict) and "include" in declared)
        if includes and extension_id != CORE_ID:
            node = _included_works(declared, label)
        else:
            node = dict(mapping(declared, label))
            kind = node.get("kind")
            if not isinstance(kind, str) or kind not in contracts:
                raise KernelError("invalid_manifest", f"{label} needs a kind: {', '.join(contracts)}.",
                                  field=label)
            if kind == "works" and extension_id != CORE_ID:
                raise KernelError("invalid_manifest", f"Include the standard works part as {WORKS_PART}.", field=label)
            contract = contracts[kind]
            required = ("kind", contract) if contract else ("kind",)
            fields(node, ("file", *required), label, required=required)
            if contract:
                string(node[contract], f"{label} {contract}")
        node["file"] = relative_path(node.get("file", "works.yaml" if node["kind"] == "works" else f"{part}.yaml"),
                                     f"{label} file")
        if node["file"] == "." or node["file"] in files:
            raise KernelError("invalid_manifest", f"{label} needs a file of its own.", field=label)
        files[node["file"]] = part
        parts[part] = node
    return parts


def _layout(value: object) -> dict[str, str]:
    layout = {}
    for folder, about in mapping(value, "layout").items():
        path = relative_path(folder, "layout folder")
        if path == "." or path in layout:
            raise KernelError("invalid_manifest", f"Invalid or repeated layout folder {folder!r}.", field="layout")
        layout[path] = string(about, f"layout {folder}")
    return layout


def _member(value: object, key: str, manifest: dict, group: str) -> str:
    if name(value, key) not in manifest[group]:
        raise KernelError("invalid_manifest", f"{key} names {value!r}, which is not declared in {group}.", field=key)
    return value  # type: ignore[return-value]


def _check_internal_names(manifest: dict[str, Any]) -> None:
    operations = manifest["operations"]
    used = [(f"skill {key}", item) for key, skill in manifest["skills"].items() for item in skill["operations"]]
    used += [(f"type {key} on_change", node["on_change"]["operation"]) for key, node in manifest["types"].items()
             if "operation" in node.get("on_change", ())]
    for label, operation in used:
        if operation not in operations:
            raise KernelError("invalid_manifest", f"{label} uses undeclared operation {operation!r}.", field=label)
    for key, skill in manifest["skills"].items():
        for alias, route in skill["use"].items():
            if parse_external(route["target"]) is None and route["target"] not in manifest["skills"]:
                raise KernelError("invalid_use", f"skill {key} use {alias} targets unknown skill {route['target']!r}.",
                                  field=f"skill {key} use {alias}")


def parse_manifest(data: dict[str, Any], contracts: Mapping[str, str | None] = STATE_CONTRACTS) -> dict[str, Any]:
    """Validate a format 2 manifest and return it with shorthand expanded and defaults filled in.

    Groups that were not declared are present as empty mappings. ``contracts`` names the kinds of
    state parts, each with the field that holds its contract.
    """
    declared = {key: value for key, value in data.items() if key != "process"}
    if type(declared.get("format")) is not int or declared["format"] != FORMAT:
        raise KernelError("invalid_manifest", f"extension.yaml must declare format: {FORMAT}.", field="format")
    known = (*_KEYS, *_CORE_KEYS) if declared.get("id") == CORE_ID else _KEYS
    fields(declared, known, "extension.yaml", required=("format", "id", "version", "description", "skills"))
    identifier = name(declared["id"], "extension id")
    manifest: dict[str, Any] = {
        "format": FORMAT, "id": identifier, "version": version(declared["version"], "extension version"),
        "description": string(declared["description"], "extension description"), "requires": {},
    }
    if "requires" in declared:
        requires = fields(mapping(declared["requires"], "requires"), (CORE_ID,), "requires")
        for key, value in requires.items():
            _requirements(value, f"requires {key}")
        manifest["requires"] = dict(requires)
    if "entry" in declared:
        manifest["entry"] = parse_section(declared["entry"], "entry")
    manifest["assemblies"] = {name(key, "assembly name"): parse_section(value, f"assembly {key}")
                              for key, value in mapping(declared.get("assemblies"), "assemblies").items()}
    manifest["skills"] = {name(key, "skill name"): _skill(value, f"skill {key}")
                          for key, value in mapping(declared["skills"], "skills").items()}
    if not manifest["skills"]:
        raise KernelError("invalid_manifest", "Declare at least one skill.", field="skills")
    manifest["operations"] = {name(key, "operation name"): _operation(value, f"operation {key}")
                              for key, value in mapping(declared.get("operations"), "operations").items()}
    overlapping = sorted(manifest["skills"].keys() & manifest["operations"].keys())
    if overlapping:
        raise KernelError("invalid_manifest", "Skill and operation names must differ.", names=overlapping)
    manifest["types"] = {name(key, "type name"): parse_note_type(value, f"type {key}")
                         for key, value in mapping(declared.get("types"), "types").items()}
    manifest["relations"] = {
        name(key, "relation name"): _relation(value, identifier, manifest["types"], f"relation {key}")
        for key, value in mapping(declared.get("relations"), "relations").items()}
    manifest["layout"] = _layout(declared.get("layout"))
    manifest["state"] = _state(declared.get("state"), identifier, contracts)
    manifest["contracts"] = {name(key, "contract name"): string(value, f"contract {key}")
                             for key, value in mapping(declared.get("contracts"), "contracts").items()}
    if "migrate" in declared:
        manifest["migrate"] = _member(declared["migrate"], "migrate", manifest, "operations")
    if "initialize" in declared:
        manifest["initialize"] = _member(declared["initialize"], "initialize", manifest, "skills")
    elif "initialize" in manifest["skills"]:
        manifest["initialize"] = "initialize"
    _check_internal_names(manifest)
    return manifest
