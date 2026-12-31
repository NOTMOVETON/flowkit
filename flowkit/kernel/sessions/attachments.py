"""Files handed over with an assignment, chosen by the input contract alone."""

from __future__ import annotations

from pathlib import Path
import re
import sqlite3
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT202012

from ..errors import KernelError
from ..io.files import read_text
from ..io.paths import PRIVATE_FOLDERS
from ..io.store import Area

MAX_ATTACHMENT_BYTES = 8 * 1024 * 1024
MAX_CHUNK = 65536
DEFAULT_CHUNK = 8192
ATTACHMENTS = Area("attachments", ((
    """CREATE TABLE attachments (
        assignment_id TEXT NOT NULL, pointer TEXT NOT NULL, kind TEXT NOT NULL,
        path TEXT NOT NULL, content TEXT, PRIMARY KEY(assignment_id, pointer))""",
),))


def _reference(resolver: Any, reference: str) -> Any:
    """Resolve a reference without consulting any external schema source."""
    if not reference.startswith("#"):
        raise KernelError("invalid_attachment", "A file input must be declared inside its contract.", ref=reference)
    return resolver.lookup(reference)


def _subresource(resolver: Any, schema: Any) -> Any:
    return resolver.in_subresource(Resource.from_contents(schema, default_specification=DRAFT202012))


def _is_text(schema: Any, resolver: Any) -> bool:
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


def _transport_kind(schema: dict, resolver: Any) -> str | None:
    """Recognize a closed object whose only field is a required text ``file`` or ``path``."""
    if schema.get("type") != "object" or schema.get("additionalProperties") is not False:
        return None
    properties = schema.get("properties", {})
    for kind in ("file", "path"):
        if set(properties) == {kind} and schema.get("required") == [kind]:
            if _is_text(properties[kind], _subresource(resolver, properties[kind])):
                return kind
    return None


def _child_pointer(pointer: str, key: str) -> str:
    return pointer + "/" + key.replace("~", "~0").replace("/", "~1")


class _Selection:
    """Walk a valid value along the parts of its schema that apply to it."""

    def __init__(self, schema: dict) -> None:
        registry: Registry = Registry()
        self.root = registry.resolver_with_root(Resource.from_contents(schema, default_specification=DRAFT202012))
        self.validator = Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
        self.found: dict[str, dict[str, str]] = {}
        self.visited: set[tuple[int, str]] = set()

    def matches(self, value: Any, branch: Any, scope: Any) -> bool:
        return next(self.validator.descend(value, branch, resolver=scope), None) is None

    def visit(self, node: Any, value: Any, pointer: str, scope: Any) -> None:
        if not isinstance(node, dict) or (id(node), pointer) in self.visited:
            return
        self.visited.add((id(node), pointer))
        kind = _transport_kind(node, scope)
        # Even a permissive matching branch cannot select a value outside its declared shape.
        if kind is not None and isinstance(value, dict) and set(value) == {kind} and isinstance(value[kind], str):
            self.found[pointer] = {"pointer": pointer, "kind": kind, "path": value[kind]}
        self._same_value(node, value, pointer, scope)
        if isinstance(value, dict):
            self._fields(node, value, pointer, scope)
        elif isinstance(value, list):
            self._items(node, value, pointer, scope)

    def _same_value(self, node: dict, value: Any, pointer: str, scope: Any) -> None:
        """Visit the schemas that apply to the value itself."""
        for keyword in ("$ref", "$dynamicRef"):
            if keyword in node:
                resolved = _reference(scope, node[keyword])
                self.visit(resolved.contents, value, pointer, resolved.resolver)
        for branch in node.get("allOf", []):
            self.visit(branch, value, pointer, _subresource(scope, branch))
        for keyword in ("oneOf", "anyOf"):
            for branch in node.get(keyword, []):
                branch_scope = _subresource(scope, branch)
                if self.matches(value, branch, branch_scope):
                    self.visit(branch, value, pointer, branch_scope)
        if "if" in node:
            condition = node["if"]
            branch = node.get("then" if self.matches(value, condition, _subresource(scope, condition)) else "else")
            if isinstance(branch, dict):
                self.visit(branch, value, pointer, _subresource(scope, branch))

    def _fields(self, node: dict, value: dict, pointer: str, scope: Any) -> None:
        for key, branch in node.get("dependentSchemas", {}).items():
            if key in value:
                self.visit(branch, value, pointer, _subresource(scope, branch))
        properties = node.get("properties", {})
        patterns = node.get("patternProperties", {})
        additional = node.get("additionalProperties")
        for key, child in value.items():
            branches = [properties[key]] if key in properties else []
            branches += [branch for pattern, branch in patterns.items() if re.search(pattern, key)]
            if not branches:
                branches = [additional]
            for branch in branches:
                if isinstance(branch, dict):
                    self.visit(branch, child, _child_pointer(pointer, key), _subresource(scope, branch))

    def _items(self, node: dict, value: list, pointer: str, scope: Any) -> None:
        prefix = node.get("prefixItems", [])
        contains = node.get("contains")
        for index, child in enumerate(value):
            child_pointer = _child_pointer(pointer, str(index))
            item = prefix[index] if index < len(prefix) else node.get("items")
            if isinstance(item, dict):
                self.visit(item, child, child_pointer, _subresource(scope, item))
            if isinstance(contains, dict):
                child_scope = _subresource(scope, contains)
                if self.matches(child, contains, child_scope):
                    self.visit(contains, child, child_pointer, child_scope)


def _selected(schema: dict, inputs: dict[str, Any]) -> list[dict[str, str]]:
    try:
        selection = _Selection(schema)
        selection.visit(schema, inputs, "", selection.root)
    except (Unresolvable, RecursionError, re.error, TypeError, ValueError, LookupError) as exc:
        raise KernelError("invalid_attachment", "Cannot evaluate the file inputs of the contract.") from exc
    return list(selection.found.values())


def _read(root: Path, path: str) -> str:
    if PRIVATE_FOLDERS & set(path.split("/")):
        raise KernelError("invalid_attachment", "Internal files and secrets cannot be attached.", path=path)
    return read_text(root, path, max_bytes=MAX_ATTACHMENT_BYTES, reject_hardlinks=True)


def capture(db: sqlite3.Connection, root: Path, assignment_id: str, schema: dict,
            inputs: dict[str, Any]) -> list[dict[str, str]]:
    """Replace the attachments of an assignment inside the caller's transaction.

    A ``file`` is copied now, a ``path`` is only checked and stays live. Any unreadable file
    raises, so the previous attachments survive together with the previous inputs.
    """
    attachments = _selected(schema, inputs)
    db.execute("DELETE FROM attachments WHERE assignment_id = ?", (assignment_id,))
    for item in attachments:
        content = _read(root, item["path"])
        db.execute("INSERT INTO attachments (assignment_id, pointer, kind, path, content) VALUES (?, ?, ?, ?, ?)",
                   (assignment_id, item["pointer"], item["kind"], item["path"],
                    content if item["kind"] == "file" else None))
    return attachments


def read_attachment(db: sqlite3.Connection, root: Path, assignment_id: str, pointer: str, offset: int = 0,
                    limit: int = DEFAULT_CHUNK) -> dict[str, Any]:
    """Return ``limit`` characters of an attachment. The caller has already checked access."""
    # A JSON schema also accepts 1.0 as an integer.
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= MAX_CHUNK:
        raise KernelError("invalid_attachment", f"Use an offset from 0 and a limit from 1 to {MAX_CHUNK}.")
    row = db.execute("SELECT kind, path, content FROM attachments WHERE assignment_id = ? AND pointer = ?",
                     (assignment_id, pointer)).fetchone()
    if row is None:
        raise KernelError("attachment_not_found", f"The assignment has no attachment at {pointer!r}.",
                          pointer=pointer)
    content = row["content"] if row["kind"] == "file" else _read(root, row["path"])
    end = offset + limit
    return {"pointer": pointer, "kind": row["kind"], "path": row["path"], "content": content[offset:end],
            "offset": offset, "next_offset": end if end < len(content) else None}
