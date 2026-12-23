"""Offline JSON Schema 2020-12 contracts for engine tools and extension values."""

from __future__ import annotations

from functools import lru_cache
import json
import re
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError, UnknownType
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT202012

from .model import EngineError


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
        raise EngineError("invalid_value", "Expected finite JSON data with string keys.") from exc


@lru_cache(maxsize=256)
def _compile(raw: str) -> Draft202012Validator:
    """Cache only validated declarations, independent of caller-owned dictionaries."""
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
                raise EngineError("invalid_schema", "Only JSON Schema 2020-12 is supported.")
            for key in ("$ref", "$dynamicRef"):
                if key not in node:
                    continue
                ref = node[key]
                if not ref.startswith("#"):
                    raise EngineError("invalid_schema", "A reference must stay inside its schema.", ref=ref)
                target = resolver.lookup(ref).contents
                if not isinstance(target, (dict, bool)):
                    raise EngineError("invalid_schema", "Reference must point to a schema.", ref=ref)
                if isinstance(target, dict):
                    targets.append((ref, id(target)))
            todo.extend(current.subresources())
        # A mapping inside an annotation such as default is arbitrary data.
        # It was never validated as a schema by the metaschema.
        for ref, target_id in targets:
            if target_id not in schema_nodes:
                raise EngineError("invalid_schema", "Reference must point to a schema keyword.", ref=ref)
        return Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
    except SchemaError as exc:
        raise EngineError("invalid_schema", exc.message, pointer=_pointer(exc.path)) from exc
    except (Unresolvable, RecursionError, re.error, TypeError, ValueError, LookupError, ArithmeticError) as exc:
        raise EngineError("invalid_schema", "Invalid schema or local reference.") from exc


def _validator(schema: dict) -> Draft202012Validator:
    if not isinstance(schema, dict):
        raise EngineError("invalid_schema", "A contract schema must be a mapping.")
    return _compile(json_text(schema))


def check_schema(schema: dict) -> None:
    _validator(schema)


def validate(schema: dict, value: object, *, label: str = "value") -> None:
    json_text(value)
    validator = _validator(schema)
    try:
        invalid = next(validator.iter_errors(value), None)
    except (Unresolvable, RecursionError, re.error, TypeError, ValueError, LookupError,
            ArithmeticError, UnknownType) as exc:
        raise EngineError("invalid_schema", f"Cannot evaluate the {label} contract.") from exc
    if invalid is not None:
        where = _pointer(invalid.absolute_path)
        reason = invalid.message
        if len(reason) > 400:
            reason = f"Constraint {invalid.validator!r} failed."
        raise EngineError("schema_validation", f"{label}{where}: {reason}", label=label,
                          pointer=where, constraint=invalid.validator)
