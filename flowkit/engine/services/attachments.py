"""Capture and retrieve assignment files selected by an explicit input schema."""

import re
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT202012

from ..files import read_text
from ..model import EngineError

MAX_ATTACHMENT_BYTES = 8 * 1024 * 1024


def _reference(resolver, reference: str):
    """Resolve a reference without consulting any external schema source."""
    if not reference.startswith("#"):
        raise EngineError("invalid_attachment", "Expected a local schema reference")
    try:
        return resolver.lookup(reference)
    except Unresolvable as exc:
        raise EngineError("invalid_attachment", "Invalid local schema reference") from exc


def _subresource(resolver, schema):
    return resolver.in_subresource(Resource.from_contents(schema, default_specification=DRAFT202012))


def _string_schema(schema, resolver) -> bool:
    seen = set()
    while isinstance(schema, dict) and id(schema) not in seen:
        if schema.get("type") == "string":
            return True
        seen.add(id(schema))
        if "$ref" not in schema:
            break
        resolved = _reference(resolver, schema["$ref"])
        schema, resolver = resolved.contents, resolved.resolver
    return False


def _transport_kind(schema: dict, resolver) -> str | None:
    if schema.get("type") != "object" or schema.get("additionalProperties") is not False:
        return None
    properties = schema.get("properties", {})
    for kind in ("file", "path"):
        if set(properties) == {kind} and schema.get("required") == [kind]:
            if _string_schema(properties[kind], _subresource(resolver, properties[kind])):
                return kind
    return None


def _child_pointer(pointer: str, key: str) -> str:
    return pointer + "/" + key.replace("~", "~0").replace("/", "~1")


def _selected_files(schema: dict, inputs: dict) -> list[dict]:
    registry = Registry()
    resolver = registry.resolver_with_root(Resource.from_contents(schema, default_specification=DRAFT202012))
    validator = Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
    selected: dict[str, dict] = {}
    visited: set[tuple[int, str]] = set()

    def matches(value, branch, scope):
        return next(validator.descend(value, branch, resolver=scope), None) is None

    def visit(node, value, pointer: str, scope) -> None:
        if not isinstance(node, dict) or (id(node), pointer) in visited:
            return
        visited.add((id(node), pointer))
        kind = _transport_kind(node, scope)
        if kind is not None and isinstance(value, dict):
            # Even a permissive matching branch cannot select a value outside
            # its declared transport shape.
            if set(value) == {kind} and isinstance(value[kind], str):
                selected[pointer] = {"pointer": pointer, "kind": kind, "path": value[kind]}

        for keyword in ("$ref", "$dynamicRef"):
            if keyword in node:
                resolved = _reference(scope, node[keyword])
                visit(resolved.contents, value, pointer, resolved.resolver)
        for branch in node.get("allOf", []):
            visit(branch, value, pointer, _subresource(scope, branch))
        for keyword in ("oneOf", "anyOf"):
            for branch in node.get(keyword, []):
                branch_scope = _subresource(scope, branch)
                if matches(value, branch, branch_scope):
                    visit(branch, value, pointer, branch_scope)
        if "if" in node:
            condition = node["if"]
            matched = matches(value, condition, _subresource(scope, condition))
            branch = node.get("then" if matched else "else")
            if isinstance(branch, dict):
                visit(branch, value, pointer, _subresource(scope, branch))

        if isinstance(value, dict):
            for key, branch in node.get("dependentSchemas", {}).items():
                if key in value:
                    visit(branch, value, pointer, _subresource(scope, branch))
            properties = node.get("properties", {})
            patterns = node.get("patternProperties", {})
            for key, child in value.items():
                child_pointer = _child_pointer(pointer, key)
                if key in properties:
                    visit(properties[key], child, child_pointer, _subresource(scope, properties[key]))
                matching = [branch for pattern, branch in patterns.items() if re.search(pattern, key)]
                for branch in matching:
                    visit(branch, child, child_pointer, _subresource(scope, branch))
                additional = node.get("additionalProperties")
                if key not in properties and not matching and isinstance(additional, dict):
                    visit(additional, child, child_pointer, _subresource(scope, additional))
        elif isinstance(value, list):
            prefix = node.get("prefixItems", [])
            for index, child in enumerate(value):
                child_pointer = _child_pointer(pointer, str(index))
                item_schema = prefix[index] if index < len(prefix) else node.get("items")
                if isinstance(item_schema, dict):
                    visit(item_schema, child, child_pointer, _subresource(scope, item_schema))
                contains = node.get("contains")
                if isinstance(contains, dict):
                    child_scope = _subresource(scope, contains)
                    if matches(child, contains, child_scope):
                        visit(contains, child, child_pointer, child_scope)

    try:
        visit(schema, inputs, "", resolver)
    except (Unresolvable, RecursionError, re.error, TypeError, ValueError, LookupError) as exc:
        raise EngineError("invalid_attachment", "Cannot evaluate the file input contract.") from exc
    return list(selected.values())


def _read_file(root: Path, path: str) -> str:
    if any(part in {".flowkit", ".git"} for part in path.split("/")):
        raise EngineError("invalid_attachment", "Cannot attach internal project files", path=path)
    return read_text(root, path, max_bytes=MAX_ATTACHMENT_BYTES, reject_hardlinks=True)


def capture(db, root: Path, assignment_id: str, schema: dict, inputs: dict) -> list[dict]:
    """Replace an assignment's file metadata and snapshots in its transaction."""
    attachments = _selected_files(schema, inputs)
    db.execute("DELETE FROM attachments WHERE assignment_id = ?", (assignment_id,))
    # Stream snapshots into this transaction one at a time. Any failed read
    # rolls back the replacement along with the assignment and its receipt.
    for attachment in attachments:
        content = _read_file(root, attachment["path"])
        db.execute(
            "INSERT INTO attachments (assignment_id, pointer, kind, path, content) VALUES (?, ?, ?, ?, ?)",
            (assignment_id, attachment["pointer"], attachment["kind"], attachment["path"],
             content if attachment["kind"] == "file" else None),
        )
    return attachments


def read_attachment(db, root: Path, assignment_id: str, pointer: str,
                    offset: int = 0, limit: int = 8192) -> dict:
    """Return a bounded part of the selected source after access is authorized."""
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 65536:
        raise EngineError("invalid_attachment", "Invalid attachment offset or limit")
    row = db.execute(
        "SELECT pointer, kind, path, content FROM attachments WHERE assignment_id = ? AND pointer = ?",
        (assignment_id, pointer),
    ).fetchone()
    if row is None:
        raise EngineError("attachment_not_found", "No attachment at the selected pointer", pointer=pointer)
    content = row["content"] if row["kind"] == "file" else _read_file(root, row["path"])
    end = offset + limit
    return {
        "pointer": row["pointer"],
        "kind": row["kind"],
        "path": row["path"],
        "text": content[offset:end],
        "offset": offset,
        "next_offset": end if end < len(content) else None,
    }
