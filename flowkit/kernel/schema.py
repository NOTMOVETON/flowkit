"""JSON Schema 2020-12 validation without network access, and the short contract form."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache
import json
import re
from types import MappingProxyType
from typing import Any, Mapping

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError, UnknownType
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT202012

from .errors import KernelError


def _pointer(parts) -> str:
    return "".join("/" + str(k).replace("~", "~0").replace("/", "~1") for k in parts)


def _check_json(value: Any) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise ValueError("Object keys must be strings.")
            _check_json(child)
    elif isinstance(value, list):
        for child in value:
            _check_json(child)
    elif value is not None and not isinstance(value, (str, bool, int, float)):
        raise ValueError("Expected a JSON value.")


def json_text(value: Any) -> str:
    """Reject Python values whose identity would change in a JSON round trip."""
    try:
        _check_json(value)
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        encoded.encode("utf-8")
        return encoded
    except (ValueError, TypeError, RecursionError) as exc:
        raise KernelError("invalid_value", "Expected finite JSON data with string keys.") from exc


@lru_cache(maxsize=256)
def _compile(raw: str) -> Draft202012Validator:
    """Memoize a pure function of the schema text; callers never share its input."""
    schema = json.loads(raw)
    try:
        Draft202012Validator.check_schema(schema)
        registry = Registry()
        root = Resource.from_contents(schema, default_specification=DRAFT202012)
        resolver = registry.resolver_with_root(root)
        todo = [root]
        schema_nodes = set()
        targets = []
        while todo:
            current = todo.pop()
            node = current.contents
            if not isinstance(node, dict):
                continue
            schema_nodes.add(id(node))
            if "$schema" in node and node["$schema"].rstrip("#") != Draft202012Validator.META_SCHEMA["$id"]:
                raise KernelError("invalid_schema", "Only JSON Schema 2020-12 is supported.")
            for key in ("$ref", "$dynamicRef"):
                if key not in node:
                    continue
                ref = node[key]
                if not ref.startswith("#"):
                    raise KernelError("invalid_schema", "A reference must stay inside its schema.", ref=ref)
                target = resolver.lookup(ref).contents
                if not isinstance(target, (dict, bool)):
                    raise KernelError("invalid_schema", "Reference must point to a schema.", ref=ref)
                if isinstance(target, dict):
                    targets.append((ref, id(target)))
            todo.extend(current.subresources())
        # A mapping inside an annotation such as default is arbitrary data.
        # It was never validated as a schema by the metaschema.
        for ref, target_id in targets:
            if target_id not in schema_nodes:
                raise KernelError("invalid_schema", "Reference must point to a schema keyword.", ref=ref)
        return Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
    except SchemaError as exc:
        raise KernelError("invalid_schema", exc.message, pointer=_pointer(exc.path)) from exc
    except (Unresolvable, RecursionError, re.error, TypeError, ValueError, LookupError, ArithmeticError) as exc:
        raise KernelError("invalid_schema", "Invalid schema or local reference.") from exc


def _validator(schema: dict) -> Draft202012Validator:
    if not isinstance(schema, dict):
        raise KernelError("invalid_schema", "A contract schema must be a mapping.")
    return _compile(json_text(schema))


def check_schema(schema: dict) -> None:
    """Reject a schema that is invalid or refers outside itself."""
    _validator(schema)


def validate(schema: dict, value: object, *, label: str = "value") -> None:
    """Check a JSON value against a schema and report the first violated constraint."""
    json_text(value)
    validator = _validator(schema)
    try:
        invalid = next(validator.iter_errors(value), None)
    except (Unresolvable, RecursionError, re.error, TypeError, ValueError, LookupError,
            ArithmeticError, UnknownType) as exc:
        raise KernelError("invalid_schema", f"Cannot evaluate the {label} contract.") from exc
    if invalid is not None:
        where = _pointer(invalid.absolute_path)
        reason = invalid.message
        if len(reason) > 400:
            reason = f"Constraint {invalid.validator!r} failed."
        raise KernelError("schema_validation", f"{label}{where}: {reason}", label=label,
                          pointer=where, constraint=invalid.validator)


SYSTEM_SOURCES: Mapping[str, str] = MappingProxyType({
    "instance.address": "Address of the instance.",
    "instance.folder": "Folder of the instance.",
    "instance.description": "Description of the instance.",
    "instance.project.code": "Folder with the code the instance works on.",
    "instance.project.docs": "Folder with the documentation the instance works on.",
    "caller.address": "Address of the calling instance.",
    "caller.folder": "Folder of the calling instance.",
    "caller.project.code": "Folder with the code the caller works on.",
    "caller.project.docs": "Folder with the documentation the caller works on.",
    "project.root": "Root folder of the project.",
    "call.mode": "agent when the skill was opened through an assignment, human in a session of its own.",
})
_SHORT_KEYS = frozenset({"required", "properties", "system", "settings"})
_RESULT_FIELDS = {
    "brief": {"type": "object", "description": "The brief actually used."},
    "assumptions": {"type": "array", "items": {"type": "string"}, "description": "Assumptions made."},
    "open_questions": {"type": "array", "items": {"type": "string"}, "description": "Questions left open."},
}


@dataclass(frozen=True)
class Contract:
    """A parsed contract: the complete schema and who fills which field.

    ``schema`` describes every field, ``system`` maps a field to the source FlowKit fills it
    from, ``settings`` maps a field to its default, ``text`` is the file as its author wrote it.
    """

    schema: dict
    system: Mapping[str, str]
    settings: Mapping[str, Any]
    text: str

    @property
    def caller_schema(self) -> dict:
        """The schema of what another party may pass: everything but system fields."""
        if not self.system:
            return self.schema
        schema = deepcopy(self.schema)
        for name in self.system:
            del schema["properties"][name]
        schema["required"] = [name for name in schema["required"] if name not in self.system]
        return schema

    def property_schema(self, name: str) -> dict:
        """The schema of one field."""
        return self.schema["properties"][name]


def _mapping(node: dict, key: str) -> dict:
    value = node.get(key, {})
    if not isinstance(value, dict):
        raise KernelError("invalid_contract", f"Contract {key} must be a mapping.", field=key)
    return value


def _property(name: str, value: object) -> dict:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        # Each constraint applies to its own type, so together they mean "not empty".
        return {"type": ["string", "number", "boolean", "array", "object"], "pattern": r"\S",
                "minItems": 1, "minProperties": 1, "description": value}
    raise KernelError("invalid_contract", f"Property {name!r} must be a description or a schema.", field=name)


def parse_contract(declaration: dict, text: str) -> Contract:
    """Parse a contract file: a full JSON Schema or the short form with field owners."""
    if "type" in declaration or "$schema" in declaration:
        ignored = sorted({"system", "settings"} & declaration.keys())
        if ignored:
            raise KernelError("invalid_contract", "Only the short contract form supports system and settings.",
                              fields=ignored)
        check_schema(declaration)
        return Contract(declaration, {}, {}, text)

    unknown = sorted(declaration.keys() - _SHORT_KEYS)
    if unknown:
        raise KernelError("invalid_contract", f"Unknown contract keys: {', '.join(unknown)}.", fields=unknown)
    properties = {name: _property(name, value) for name, value in _mapping(declaration, "properties").items()}
    system = _mapping(declaration, "system")
    settings = _mapping(declaration, "settings")
    for name, source in system.items():
        if not isinstance(source, str) or source not in SYSTEM_SOURCES:
            raise KernelError("invalid_contract", f"Unknown source {source!r} of system field {name!r}.",
                              field=name, sources=list(SYSTEM_SOURCES))
        properties.setdefault(name, {"type": "string", "description": SYSTEM_SOURCES[source]})
    shared = sorted(system.keys() & settings.keys())
    if shared:
        raise KernelError("invalid_contract", "A field is either a system field or a setting.", fields=shared)
    required = declaration.get("required", [])
    if not isinstance(required, list) or any(not isinstance(name, str) for name in required):
        raise KernelError("invalid_contract", "Contract required must be a list of field names.")
    undeclared = sorted({*required, *settings} - properties.keys())
    if undeclared:
        raise KernelError("invalid_contract", f"Declare these fields in properties: {', '.join(undeclared)}.",
                          fields=undeclared)
    schema = {"type": "object", "additionalProperties": False, "required": required, "properties": properties}
    check_schema(schema)
    for name, default in settings.items():
        validate(properties[name], default, label=f"default of setting {name}")
    return Contract(schema, system, settings, text)


def with_result_fields(contract: Contract) -> Contract:
    """Turn a contract into the form of a skill result.

    A result never carries system fields and may always report the brief, assumptions and
    open questions.
    """
    schema = deepcopy(contract.caller_schema)
    properties = schema.setdefault("properties", {})
    for name, declaration in _RESULT_FIELDS.items():
        properties.setdefault(name, deepcopy(declaration))
    return Contract(schema, {}, {}, contract.text)
