"""Which inputs count as files, how they are stored and what may be read."""

import os
from pathlib import Path

import pytest

from flowkit.kernel.errors import KernelError
from flowkit.kernel.schema import validate
from flowkit.kernel.sessions import attachments
from flowkit.kernel.sessions.attachments import ATTACHMENTS, capture, read_attachment
from flowkit.kernel.sessions.store import Store


def transport(kind: str) -> dict:
    return {
        "type": "object",
        "properties": {kind: {"type": "string"}},
        "required": [kind],
        "additionalProperties": False,
    }


def register(root: Path, schema: dict, value: dict, assignment: str = "a") -> list[dict]:
    validate(schema, value)
    with Store(root).transaction(ATTACHMENTS) as db:
        return capture(db, root, assignment, schema, value)


def read(root: Path, pointer: str, assignment: str = "a", **kwargs) -> dict:
    with Store(root).transaction(ATTACHMENTS, write=False) as db:
        return read_attachment(db, root, assignment, pointer, **kwargs)


def test_snapshots_and_live_paths_have_distinct_storage_and_reads(tmp_path):
    source = tmp_path / "source.md"
    source.write_text("αβγdelta", encoding="utf-8")
    schema = {"type": "object", "properties": {"scope": transport("file"), "current": transport("path")}}
    assert register(tmp_path, schema, {"scope": {"file": source.name}, "current": {"path": source.name}}) == [
        {"pointer": "/scope", "kind": "file", "path": source.name},
        {"pointer": "/current", "kind": "path", "path": source.name},
    ]
    source.write_text("changed", encoding="utf-8")
    assert read(tmp_path, "/scope", offset=1, limit=2) == {
        "pointer": "/scope", "kind": "file", "path": source.name,
        "content": "βγ", "offset": 1, "next_offset": 3,
    }
    assert read(tmp_path, "/scope", offset=3)["content"] == "delta"
    assert read(tmp_path, "/scope", offset=3)["next_offset"] is None
    assert read(tmp_path, "/scope", offset=100)["content"] == ""
    assert read(tmp_path, "/current")["content"] == "changed"
    with Store(tmp_path).transaction(ATTACHMENTS, write=False) as db:
        rows = db.execute("SELECT kind, content FROM attachments WHERE assignment_id='a'").fetchall()
        assert {row["kind"]: row["content"] for row in rows} == {"file": "αβγdelta", "path": None}
    source.unlink()
    assert read(tmp_path, "/scope")["content"] == "αβγdelta"
    with pytest.raises(KernelError):
        read(tmp_path, "/current")


def test_explicit_schema_references_nested_pointers_and_matching_branches(tmp_path):
    (tmp_path / "f.md").write_text("hello", encoding="utf-8")
    schema = {
        "$defs": {
            "file/ref": transport("file"),
            "path~ref": {**transport("path"), "$anchor": "livePath"},
            "text": {"type": "string"},
        },
        "type": "object",
        "properties": {
            "nested~list/": {
                "type": "array",
                "items": {"oneOf": [{"$ref": "#/$defs/file~1ref"}, {"type": "number"}]},
            },
            "selected": {"anyOf": [{"$ref": "#livePath"}, {"type": "number"}]},
            "literal": {"anyOf": [{
                **transport("file"), "properties": {"file": {"type": "string", "pattern": "^real/"}},
            }, {}]},
            "field_ref": {**transport("file"), "properties": {"file": {"$ref": "#/$defs/text"}}},
            "format_branch": {"anyOf": [{
                **transport("file"), "properties": {"file": {"type": "string", "format": "date"}},
            }, {}]},
        },
    }
    values = {
        "nested~list/": [{"file": "f.md"}, 42],
        "selected": {"path": "f.md"},
        "literal": {"file": "missing.md"},
        "field_ref": {"file": "f.md"},
        "format_branch": {"file": "missing.md"},
    }
    assert {item["pointer"] for item in register(tmp_path, schema, values)} == {
        "/nested~0list~1/0", "/selected", "/field_ref",
    }
    assert read(tmp_path, "/nested~0list~1/0")["content"] == "hello"
    assert read(tmp_path, "/selected")["kind"] == "path"
    with pytest.raises(KernelError, match="no attachment"):
        read(tmp_path, "/literal")


def test_literal_file_looking_values_never_trigger_reads(tmp_path, monkeypatch):
    def fail_read(*args, **kwargs):
        pytest.fail("Literal values must not read any project file")

    monkeypatch.setattr(attachments, "_read", fail_read)
    open_object = {"type": "object", "properties": {"file": {"type": "string"}}, "required": ["file"]}
    untyped = {key: value for key, value in transport("file").items() if key != "type"}
    not_required = {**transport("file"), "required": []}
    schema = {"type": "object", "properties": {
        "string": {"type": "string"}, "data": {}, "open": open_object,
        "untyped": untyped, "not_required": not_required,
        "number": {**transport("file"), "properties": {"file": {"type": "number"}}},
    }}
    value = {
        "string": "missing.md", "data": {"file": "missing.md", "path": "missing.md"},
        "open": {"file": "missing.md"}, "untyped": {"file": "missing.md"},
        "not_required": {"file": "missing.md"}, "number": {"file": 12},
    }
    assert register(tmp_path, schema, value) == []


def test_replacement_is_atomic_and_removes_previous_transport(tmp_path):
    (tmp_path / "old").write_text("old", encoding="utf-8")
    (tmp_path / "new").write_text("new", encoding="utf-8")
    schema = {"type": "object", "properties": {"first": transport("file"), "second": transport("file")}}
    register(tmp_path, schema, {"first": {"file": "old"}})
    with pytest.raises(KernelError):
        register(tmp_path, schema, {"first": {"file": "new"}, "second": {"file": "missing"}})
    assert read(tmp_path, "/first")["content"] == "old"
    assert register(tmp_path, schema, {"second": {"file": "new"}}) == [
        {"pointer": "/second", "kind": "file", "path": "new"},
    ]
    with pytest.raises(KernelError, match="no attachment"):
        read(tmp_path, "/first")
    assert read(tmp_path, "/second")["content"] == "new"
    with pytest.raises(KernelError, match="no attachment"):
        read(tmp_path, "/second", assignment="unrelated")


@pytest.mark.parametrize("kind", ["file", "path"])
def test_path_permission_and_file_type_boundaries(tmp_path, kind):
    root = tmp_path / "project"
    root.mkdir()
    outside = tmp_path / "secret"
    outside.write_text("secret", encoding="utf-8")
    (root / "source").write_text("public", encoding="utf-8")
    (root / ".git").mkdir()
    (root / ".git" / "config").write_text("internal", encoding="utf-8")
    (root / ".flowkit").mkdir()
    (root / ".flowkit" / "metadata").write_text("internal", encoding="utf-8")
    (root / "link").symlink_to(outside)
    (root / "inside-link").symlink_to(root / "source")
    (root / "linked-directory").symlink_to(tmp_path, target_is_directory=True)
    (root / "hard-link").hardlink_to(outside)
    (root / "directory").mkdir()
    os.mkfifo(root / "fifo")
    (root / "binary").write_bytes(b"\xff")
    inaccessible = root / "unreadable"
    inaccessible.write_text("restricted", encoding="utf-8")
    inaccessible.chmod(0)
    forbidden = [
        str(outside), "../secret", "./source", "directory/../source", ".git/config", ".flowkit/metadata",
        "link", "inside-link", "linked-directory/secret", "hard-link", "directory", "fifo", "binary", "missing",
        "source\0", "C:\\secret", "",
    ]
    if os.getuid() != 0:
        forbidden.append("unreadable")
    try:
        for path in forbidden:
            with pytest.raises(KernelError):
                register(root, transport(kind), {kind: path})
    finally:
        inaccessible.chmod(0o600)
    assert register(root, transport(kind), {kind: "source"}) == [
        {"pointer": "", "kind": kind, "path": "source"},
    ]
    assert read(root, "")["content"] == "public"
    if kind == "path":
        (root / "source").unlink()
        (root / "source").symlink_to(outside)
        with pytest.raises(KernelError):
            read(root, "")


def test_file_and_chunk_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(attachments, "MAX_ATTACHMENT_BYTES", 8)
    source = tmp_path / "source"
    source.write_bytes(b"123456789")
    with pytest.raises(KernelError):
        register(tmp_path, transport("file"), {"file": "source"})
    source.write_bytes(b"12345678")
    register(tmp_path, transport("path"), {"path": "source"})
    assert read(tmp_path, "", limit=1)["content"] == "1"
    for kwargs in ({"offset": -1}, {"offset": True}, {"limit": 0}, {"limit": 65537}, {"limit": True}):
        with pytest.raises(KernelError):
            read(tmp_path, "", **kwargs)
    source.write_bytes(b"123456789")
    with pytest.raises(KernelError):
        read(tmp_path, "")


def test_local_reference_scope_does_not_select_an_unrelated_transport(tmp_path):
    schema = {
        "$id": "https://example.test/contract",
        "$defs": {"file": {**transport("file"), "$anchor": "shared"}},
        "type": "object",
        "properties": {
            "nested": {
                "$id": "nested",
                "$defs": {"literal": {"$anchor": "shared"}},
                "type": "object",
                "properties": {"value": {"$ref": "#shared"}},
            },
        },
    }
    assert register(tmp_path, schema, {"nested": {"value": {"file": "missing"}}}) == []


def test_conditional_contract_selects_only_the_active_file_inputs(tmp_path):
    (tmp_path / "source").write_text("selected", encoding="utf-8")
    schema = {
        "type": "object",
        "if": {"required": ["capture"]},
        "then": {"properties": {"source": transport("file")}},
        "else": {"properties": {"alternate": transport("file")}},
        "dependentSchemas": {"capture": {"properties": {"current": transport("path")}}},
        "properties": {"extra": {"type": "array", "contains": transport("file")}},
    }
    inputs = {
        "capture": True,
        "source": {"file": "source"},
        "alternate": {"file": "missing"},
        "current": {"path": "source"},
        "extra": ["literal", {"file": "source"}],
    }
    assert {item["pointer"] for item in register(tmp_path, schema, inputs)} == {
        "/source", "/current", "/extra/1",
    }


def test_failed_replacement_preserves_every_original_snapshot(tmp_path):
    source = tmp_path / "source"
    source.write_text("before", encoding="utf-8")
    schema = {"type": "object", "additionalProperties": transport("file")}
    register(tmp_path, schema, {"first": {"file": "source"}})
    source.write_text("after", encoding="utf-8")
    with pytest.raises(KernelError):
        register(tmp_path, schema, {"first": {"file": "source"}, "second": {"file": "missing"}})
    assert read(tmp_path, "/first")["content"] == "before"
