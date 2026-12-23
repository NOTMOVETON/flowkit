import io
import json
from unittest.mock import Mock

import pytest

from flowkit.codex import mcp


_REAL_BOOTSTRAP_CALL = mcp.bootstrap.call


def request(method, params=None, request_id=1):
    return {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}}


def tool(name, arguments=None, metadata=None, request_id=1):
    return request("tools/call", {
        "name": name, "arguments": arguments or {}, "_meta": metadata or {},
    }, request_id)


def exchange(*messages, output=None):
    input_stream = io.StringIO("".join(
        (message if isinstance(message, str) else json.dumps(message)) + "\n"
        for message in messages
    ))
    if output is None:
        output = io.StringIO()
    status = mcp.serve(input_stream, output)
    return status, [json.loads(line) for line in output.getvalue().splitlines()]


def structured(reply):
    return reply["result"]["structuredContent"]


@pytest.fixture
def environment(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    root = tmp_path / "project"
    other = tmp_path / "other"
    active = {root, other}
    bindings = {}
    catalog = {
        "open": {"description": "Open context", "inputSchema": {
            "type": "object", "properties": {"full": {"type": "boolean"}},
            "additionalProperties": False,
        }},
        "notes.read": {"description": "Read note", "inputSchema": {"type": "object"}},
        "call": {"description": "Call operation", "inputSchema": {"type": "object"}},
        "notes.save": {"description": "Save note", "inputSchema": {"type": "object"}},
        "future.operation": {"description": "Unknown effects", "inputSchema": {"type": "object"}},
        "acknowledge": {"description": "Private confirmation", "inputSchema": {"type": "object"}},
        "admin.install": {"description": "Administrator only", "inputSchema": {"type": "object"}},
    }
    monkeypatch.setattr(mcp.api, "TOOLS", catalog)
    monkeypatch.setattr(mcp.registry, "lookup", lambda thread: (
        bindings.get(thread) if bindings.get(thread) in active else None
    ))
    monkeypatch.setattr(mcp.registry, "resolve", lambda path: path if path in active else None)
    monkeypatch.setattr(mcp.registry, "bind", lambda thread, path, *, replace: bindings.update({thread: path}))
    confirmation = Mock()
    engine = Mock(return_value=({"ok": True, "text": "Project context"}, confirmation))
    monkeypatch.setattr(mcp.bootstrap, "call", engine)
    return root, other, active, bindings, catalog, engine, confirmation


def test_lifecycle_and_public_catalog(environment):
    _, _, _, _, catalog, engine, _ = environment
    status, replies = exchange(
        request("initialize", {"protocolVersion": "2025-06-18"}),
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        request("tools/list", request_id="catalog"),
        request("ping", request_id=3),
    )
    assert status == 0
    assert len(replies) == 3
    assert replies[0]["result"]["protocolVersion"] == "2025-06-18"
    assert "tools" in replies[0]["result"]["capabilities"]
    tools = {item["name"]: item for item in replies[1]["result"]["tools"]}
    assert set(tools) == {
        "flowkit_identity", "flowkit_open", "flowkit_notes_read", "flowkit_call",
        "flowkit_notes_save", "flowkit_future_operation",
    }
    for name in ("flowkit_identity", "flowkit_open", "flowkit_notes_read"):
        assert tools[name]["annotations"] == {
            "readOnlyHint": True, "destructiveHint": False, "openWorldHint": False,
        }
    for name in ("flowkit_call", "flowkit_notes_save", "flowkit_future_operation"):
        assert "annotations" not in tools[name]
    schema = tools["flowkit_open"]["inputSchema"]
    assert schema["properties"]["full"] == {"type": "boolean"}
    assert schema["properties"]["project"]["type"] == "string"
    assert schema["additionalProperties"] is False
    assert "project" not in catalog["open"]["inputSchema"]["properties"]
    assert replies[2] == {"jsonrpc": "2.0", "id": 3, "result": {}}
    engine.assert_not_called()


def test_explicit_binding_and_thread_identity(environment):
    root, other, _, bindings, _, engine, confirmation = environment
    bindings["main"] = other
    parent = {"threadId": "main", "sessionId": "main"}
    worker = {"threadId": "worker", "sessionId": "main"}
    sibling = {"threadId": "sibling", "sessionId": "main"}
    status, replies = exchange(
        tool("flowkit_identity", metadata=worker),
        tool("flowkit_open", metadata=worker),
        tool("flowkit_open", {"project": str(root), "full": True}, worker),
        tool("flowkit_identity", metadata=worker),
        tool("flowkit_open", metadata=sibling),
        tool("flowkit_identity", metadata=parent),
        tool("flowkit_open", {"project": str(other)}, worker),
    )
    assert status == 0
    assert structured(replies[0]) == {"ok": True, "session": "worker"}
    assert structured(replies[1])["error"]["code"] == "project_required"
    assert replies[2]["result"]["content"] == [{"type": "text", "text": "Project context"}]
    assert structured(replies[3]) == {"ok": True, "session": "worker", "project": str(root)}
    assert structured(replies[4])["error"]["code"] == "project_required"
    assert structured(replies[5])["project"] == str(other)
    assert structured(replies[6])["error"]["code"] == "project_mismatch"
    engine.assert_called_once_with(root, "worker", "open", {"full": True})
    confirmation.assert_called_once_with()


def test_fallback_binding_does_not_use_shared_session_id(environment):
    root, _, _, bindings, _, engine, _ = environment
    bindings["main"] = root
    metadata = {"sessionId": "main"}
    _, first = exchange(
        tool("flowkit_identity", metadata=metadata),
        tool("flowkit_identity", {"project": str(root)}, metadata),
        tool("flowkit_open", metadata=metadata),
    )
    _, second = exchange(tool("flowkit_identity", metadata=metadata), tool("flowkit_open", metadata=metadata))
    fallback = structured(first[0])["session"]
    assert fallback != "main"
    assert structured(first[0]) == {"ok": True, "session": fallback}
    assert structured(first[1]) == {"ok": True, "session": fallback, "project": str(root)}
    assert structured(second[0])["session"] != fallback
    assert structured(second[1])["error"]["code"] == "project_required"
    engine.assert_called_once_with(root, fallback, "open", {})


def test_rechecks_activation_for_each_call(environment):
    root, _, active, bindings, _, engine, _ = environment
    bindings["worker"] = root
    active.remove(root)
    _, replies = exchange(
        tool("flowkit_open", metadata={"threadId": "worker"}),
        tool("flowkit_open", {"project": str(root)}, {"threadId": "worker"}),
        tool("flowkit_open", {"project": "relative"}),
    )
    assert [structured(reply)["error"]["code"] for reply in replies] == [
        "project_required", "inactive_project", "invalid_project",
    ]
    assert all(reply["result"]["isError"] for reply in replies)
    engine.assert_not_called()


def test_malformed_requests_do_not_break_connection(environment):
    _, _, _, _, _, engine, _ = environment
    _, replies = exchange(
        "{", "[]", '{"jsonrpc":"2.0","id":true,"method":"ping"}',
        request("invalid"),
        tool("flowkit_acknowledge"),
        tool("flowkit_open", metadata={"threadId": []}),
        request("tools/call", {"name": "flowkit_open", "arguments": []}),
        request("ping"),
    )
    assert [reply["error"]["code"] for reply in replies[:-1]] == [
        -32700, -32600, -32600, -32601, -32602, -32602, -32602,
    ]
    assert replies[-1]["result"] == {}
    engine.assert_not_called()


def test_ambiguous_or_malformed_calls_cannot_trigger_mutations(environment):
    root, _, _, _, _, engine, _ = environment
    valid = tool("flowkit_call", {"project": str(root)}, {"threadId": "worker"})
    encoded = json.dumps(valid)
    _, replies = exchange(
        valid | {"id": None}, valid | {"id": 2.5},
        {k: v for k, v in valid.items() if k != "id"},
        encoded.replace('"worker"', '"worker", "threadId": "sibling"'),
        encoded.replace('"worker"', '1e1000'),
        tool("flowkit_call", {"project": str(root)}, {"threadId": "a b"}),
    )
    assert [reply["error"]["code"] for reply in replies] == [-32600, -32600, -32700, -32700, -32602]
    engine.assert_not_called()


def test_tool_failure_is_structured_and_never_acknowledged(environment):
    root, _, _, _, _, engine, confirmation = environment
    error = {"ok": False, "error": {"code": "invalid_input", "message": "Missing address", "details": {}}}
    engine.return_value = (error, confirmation)
    _, replies = exchange(tool("flowkit_open", {"project": str(root)}))
    assert structured(replies[0]) == error
    assert replies[0]["result"]["isError"] is True
    assert "Missing address" in replies[0]["result"]["content"][0]["text"]
    confirmation.assert_not_called()


def test_acknowledgment_runs_after_flush(environment):
    root, _, _, _, _, _, confirmation = environment
    output = io.StringIO()
    output.flush = Mock()
    confirmation.side_effect = lambda: output.flush.assert_called_once_with()
    status, replies = exchange(tool("flowkit_open", {"project": str(root)}), output=output)
    assert status == 0
    assert structured(replies[0])["ok"]
    confirmation.assert_called_once_with()


@pytest.mark.parametrize("failure", ["write", "partial", "flush"])
def test_failed_delivery_does_not_acknowledge(environment, failure):
    root, _, _, _, _, _, confirmation = environment
    output = io.StringIO()
    if failure == "write":
        output.write = Mock(side_effect=BrokenPipeError())
    elif failure == "partial":
        output.write = Mock(return_value=1)
    else:
        output.flush = Mock(side_effect=BrokenPipeError())
    status, _ = exchange(tool("flowkit_open", {"project": str(root)}), output=output)
    assert status != 0
    confirmation.assert_not_called()


def test_engine_delivery_token_is_private(environment, monkeypatch):
    root, _, _, _, _, _, _ = environment
    delivery = {"instruction": "opaque-digest"}
    dispatch = Mock(side_effect=[
        {"ok": True, "text": "Instructions", "delivered": delivery},
        {"ok": True},
    ])
    monkeypatch.setattr(mcp.api, "dispatch", dispatch)
    monkeypatch.setattr(mcp.bootstrap, "call", _REAL_BOOTSTRAP_CALL)
    _, replies = exchange(tool("flowkit_open", {"project": str(root)}, {"threadId": "worker"}))
    assert structured(replies[0]) == {"ok": True, "text": "Instructions"}
    assert "opaque-digest" not in json.dumps(replies)
    assert [entry.args for entry in dispatch.call_args_list] == [
        (root, "worker", "open", {}), (root, "worker", "acknowledge", {"delivered": delivery}),
    ]


def test_extension_receipt_cannot_trigger_context_acknowledgement(environment, monkeypatch):
    root, _, _, _, _, _, _ = environment
    receipt = {"ok": True, "mutation": True, "revision": 4, "delivered": ["notice"], "text": "Done"}
    dispatch = Mock(return_value=receipt)
    monkeypatch.setattr(mcp.api, "dispatch", dispatch)
    monkeypatch.setattr(mcp.bootstrap, "call", _REAL_BOOTSTRAP_CALL)
    _, replies = exchange(tool("flowkit_call", {"project": str(root)}, {"threadId": "worker"}))
    assert structured(replies[0]) == receipt
    assert json.loads(replies[0]["result"]["content"][0]["text"]) == receipt
    dispatch.assert_called_once_with(root, "worker", "call", {})


def test_unexpected_engine_errors_do_not_expose_details(environment):
    root, _, _, _, _, engine, confirmation = environment
    engine.side_effect = ValueError("Private failure details")
    status, replies = exchange(tool("flowkit_open", {"project": str(root)}), request("ping"))
    assert status == 0
    assert replies[0]["error"] == {"code": -32603, "message": "Internal server error"}
    assert replies[1]["result"] == {}
    confirmation.assert_not_called()


def test_unserializable_delivery_is_not_acknowledged(environment):
    root, _, _, _, _, engine, confirmation = environment
    engine.return_value = ({"ok": True, "text": "Context", "invalid": object()}, confirmation)
    status, replies = exchange(tool("flowkit_open", {"project": str(root)}), request("ping"))
    assert status == 0
    assert replies[0]["error"]["code"] == -32603
    assert replies[1]["result"] == {}
    confirmation.assert_not_called()


def test_active_scope_with_real_registry(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    root = tmp_path / "project"
    root.mkdir()
    (root / "flowkit.yaml").write_text("format: 1\n", encoding="utf-8")
    nested = root / "private"
    nested.mkdir()
    (nested / "flowkit.yaml").write_text("format: 1\n", encoding="utf-8")
    mcp.registry.activate(root)
    dispatch = Mock(return_value={"ok": True, "text": "Context"})
    monkeypatch.setattr(mcp.api, "dispatch", dispatch)
    metadata = {"threadId": "worker"}
    _, replies = exchange(
        tool("flowkit_open", {"project": str(nested)}, metadata),
        tool("flowkit_open", {"project": str(root)}, metadata),
        tool("flowkit_open", metadata=metadata),
    )
    assert structured(replies[0])["error"]["code"] == "inactive_project"
    assert all(structured(reply)["ok"] for reply in replies[1:])
    assert [entry.args for entry in dispatch.call_args_list] == [(root, "worker", "open", {})] * 2
    mcp.registry.deactivate(root)
    _, replies = exchange(tool("flowkit_open", metadata=metadata))
    assert structured(replies[0])["error"]["code"] == "project_required"
    assert dispatch.call_count == 2
