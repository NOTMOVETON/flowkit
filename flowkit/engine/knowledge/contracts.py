"""Public knowledge tool contracts and the metadata of a stored Markdown edition."""

from jsonschema import Draft202012Validator

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
VERSION = r"[1-9][0-9]{0,17}"
NAME = r"[a-z][a-z0-9_-]*"
SEMVER = r"(?:0|[1-9][0-9]*)"

_ID = {"type": "string", "pattern": f"^{UUID}$", "maxLength": 36}
_ADDRESS = {"type": "string", "pattern": rf"^{NAME}(?:\.{NAME})*$"}
_DEFINITION = {
    "type": "string",
    "pattern": rf"^{NAME}\.{NAME}@{SEMVER}\.{SEMVER}\.{SEMVER}$",
}
_POSITIVE = {"type": "integer", "minimum": 1}


def _object(properties: dict, *required: str) -> dict:
    return {"type": "object", "additionalProperties": False,
            "properties": properties, "required": list(required)}


_LINK = _object({
    "relation": _DEFINITION,
    "target": {
        "oneOf": [
            _object({"kind": {"const": "note"}, "id": _ID, "version": _POSITIVE},
                    "kind", "id", "version"),
            _object({"kind": {"const": "instance"}, "id": _ADDRESS}, "kind", "id"),
        ],
    },
}, "relation", "target")

_METADATA = {
    "id": _ID,
    "type": _DEFINITION,
    "relations": {"type": "array", "items": _LINK, "uniqueItems": True},
    "human_accepted": {
        "type": "boolean",
        "description": "Set true only for explicit human acceptance of this edition.",
    },
}

HEADER = Draft202012Validator(
    _object({**_METADATA, "version": _POSITIVE}, "id", "version", "type", "relations")
)

KNOWLEDGE_TOOLS = {
    "notes.save": {
        "description": "Publish a note edition with its exact links. Keep the ID when retrying.",
        "inputSchema": _object({
            **_METADATA,
            "instance": _ADDRESS,
            "expected_version": {"type": "integer", "minimum": 0,
                                 "description": "Zero to create, current version to update."},
            "body": {"type": "string", "pattern": r"\S", "description": "Markdown text."},
        }, "instance", "id", "expected_version", "body"),
    },
    "notes.read": {
        "description": "Read one note by UUID (latest) or UUID@version (exact).",
        "inputSchema": _object({
            "instance": _ADDRESS,
            "ref": {"type": "string", "pattern": rf"^{UUID}(?:@{VERSION})?$"},
        }, "instance", "ref"),
    },
    "search": {
        "description": (
            "Search one instance or space. Supply query, semantic_refs or both. "
            "Follow exact links at most depth steps."
        ),
        "inputSchema": _object({
            "instance": _ADDRESS,
            "space": _ADDRESS,
            "query": {"type": "string", "pattern": r"\S"},
            "semantic_refs": {
                "type": "array", "minItems": 1,
                "items": _object({
                    "instance": _ADDRESS,
                    "ref": {"type": "string", "pattern": rf"^{UUID}@{VERSION}$"},
                }, "instance", "ref"),
            },
            "depth": {"type": "integer", "minimum": 0, "maximum": 8, "default": 0},
            "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
        }),
    },
}
