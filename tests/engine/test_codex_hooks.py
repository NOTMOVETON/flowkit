import io
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from flowkit.codex import hooks


@pytest.fixture
def isolated_profile(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))


@pytest.fixture
def adapter(monkeypatch, tmp_path, isolated_profile):
    root = tmp_path / "project"
    resolver = Mock(return_value=root)
    bind = Mock()
    acknowledge = Mock()
    call = Mock(return_value=({"ok": True, "text": "Project entry"}, acknowledge))
    monkeypatch.setattr(hooks.registry, "resolve", resolver)
    monkeypatch.setattr(hooks.registry, "bind", bind)
    monkeypatch.setattr(hooks.bootstrap, "call", call)
    return root, resolver, bind, call, acknowledge


def start_event(root: Path, source: str = "startup") -> dict:
    return {
        "hook_event_name": "SessionStart",
        "source": source,
        "session_id": "root-thread",
        "cwd": str(root / "docs"),
    }


def worker_event(root: Path, worker: str = "worker-thread") -> dict:
    return {
        "hook_event_name": "SubagentStart",
        "session_id": "root-thread",
        "agent_id": worker,
        "agent_type": "default",
        "cwd": str(root),
    }


def invoke(event: dict) -> dict:
    output = io.StringIO()
    assert hooks.main(io.StringIO(json.dumps(event)), output) == 0
    return json.loads(output.getvalue())


@pytest.mark.parametrize("source", ["startup", "resume", "clear", "compact", "fork"])
def test_root_lifecycle_opens_full_project(adapter, source):
    root, resolve, bind, call, acknowledge = adapter
    response = invoke(start_event(root, source))
    assert response == {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": "Project entry",
        }
    }
    resolve.assert_called_once_with(root / "docs")
    bind.assert_called_once_with("root-thread", root)
    expected = [(root, "root-thread", "open", {"full": True})]
    if source in {"resume", "clear", "compact"}:
        expected.insert(0, (root, "root-thread", "reset", {}))
    assert [entry.args for entry in call.call_args_list] == expected
    acknowledge.assert_called_once_with()


def test_unrecoverable_cache_reset_requests_explicit_recovery(adapter):
    root, _, _, call, acknowledge = adapter
    call.return_value = ({"ok": False}, None)
    response = invoke(start_event(root, "compact"))
    assert "full=true" in response["systemMessage"]
    call.assert_called_once_with(root, "root-thread", "reset", {})
    acknowledge.assert_not_called()


def test_workers_bind_distinct_threads_with_assignment_guidance(adapter):
    root, resolve, bind, call, acknowledge = adapter
    for worker in ("worker-thread", "sibling-thread"):
        response = invoke(worker_event(root, worker))
        context = response["hookSpecificOutput"]
        assert context["hookEventName"] == "SubagentStart"
        assert "flowkit_identity" in context["additionalContext"]
        assert "assignment_id" in context["additionalContext"]
        assert "Project entry" not in context["additionalContext"]
        bind.assert_called_with(worker, root)
    assert bind.call_count == 2
    call.assert_not_called()
    acknowledge.assert_not_called()


@pytest.mark.parametrize("event_factory,thread", [(start_event, "root-thread"), (worker_event, "worker-thread")])
def test_outside_active_project_unbinds(adapter, event_factory, thread):
    root, resolve, bind, call, acknowledge = adapter
    resolve.return_value = None
    assert invoke(event_factory(root)) == {}
    bind.assert_called_once_with(thread, None)
    call.assert_not_called()
    acknowledge.assert_not_called()


@pytest.mark.parametrize(
    "overrides",
    [
        {"session_id": ""},
        {"session_id": []},
        {"cwd": "relative/path"},
        {"cwd": "/bad\0path"},
        {"cwd": None},
        {"source": "unknown"},
        {"source": []},
        {"hook_event_name": []},
        {"hook_event_name": "SubagentStart", "agent_id": "root-thread"},
        {"hook_event_name": "SubagentStart", "agent_id": None},
    ],
)
def test_invalid_event_has_no_binding_or_engine_access(adapter, overrides):
    root, resolve, bind, call, acknowledge = adapter
    assert "systemMessage" in invoke(start_event(root) | overrides)
    resolve.assert_not_called()
    bind.assert_not_called()
    call.assert_not_called()
    acknowledge.assert_not_called()


def test_unknown_event_is_ignored(adapter):
    root, resolve, bind, call, acknowledge = adapter
    assert invoke({"hook_event_name": "PreToolUse"}) == {}
    resolve.assert_not_called()
    bind.assert_not_called()
    call.assert_not_called()
    acknowledge.assert_not_called()


def test_malformed_json_is_reported_without_raw_content(adapter):
    output = io.StringIO()
    assert hooks.main(io.StringIO('{"private data"'), output) == 0
    assert "systemMessage" in json.loads(output.getvalue())
    assert "private data" not in output.getvalue()
    adapter[1].assert_not_called()


def test_engine_error_does_not_deliver_or_acknowledge(adapter):
    root, _, _, call, acknowledge = adapter
    call.return_value = (
        {"ok": False, "error": {"message": "private engine detail"}},
        acknowledge,
    )
    response = invoke(start_event(root))
    assert "systemMessage" in response
    assert "private engine detail" not in str(response)
    acknowledge.assert_not_called()


def test_unexpected_error_is_reported_without_traceback(adapter):
    root, resolve, bind, call, acknowledge = adapter
    resolve.side_effect = RuntimeError("private stack detail")
    response = invoke(start_event(root))
    assert "systemMessage" in response
    assert "private stack detail" not in str(response)
    bind.assert_not_called()
    call.assert_not_called()
    acknowledge.assert_not_called()


@pytest.mark.parametrize("failure", ["write", "partial", "flush"])
def test_acknowledgement_is_skipped_when_output_fails(adapter, failure):
    root, _, _, call, acknowledge = adapter
    output = Mock()
    output.write.side_effect = len
    if failure == "write":
        output.write.side_effect = BrokenPipeError()
    elif failure == "partial":
        output.write.side_effect = lambda value: len(value) - 1
    else:
        output.flush.side_effect = BrokenPipeError()
    assert hooks.main(io.StringIO(json.dumps(start_event(root))), output) == 1
    call.assert_called_once()
    acknowledge.assert_not_called()


def test_acknowledgement_follows_successful_flush(adapter):
    root, _, _, _, acknowledge = adapter
    output = Mock()
    output.write.side_effect = len
    order = Mock()
    order.attach_mock(output, "output")
    order.attach_mock(acknowledge, "acknowledge")
    assert hooks.main(io.StringIO(json.dumps(start_event(root))), output) == 0
    assert [entry[0] for entry in order.mock_calls] == [
        "output.write",
        "output.flush",
        "acknowledge",
    ]


def test_inactive_nested_project_clears_previous_binding(
    monkeypatch, tmp_path, isolated_profile
):
    root = tmp_path / "project"
    docs = root / "docs"
    docs.mkdir(parents=True)
    (root / "flowkit.yaml").write_text("format: 1\n")
    hooks.registry.activate(root)
    call = Mock(return_value=({"ok": True, "text": "Project entry"}, None))
    monkeypatch.setattr(hooks.bootstrap, "call", call)

    assert "hookSpecificOutput" in invoke(start_event(root))
    assert hooks.registry.lookup("root-thread") == root
    call.reset_mock()

    # A nested project marker takes precedence over the active outer project.
    (docs / "flowkit.yaml").write_text("format: 1\n")
    assert invoke(start_event(root, "resume")) == {}
    assert hooks.registry.lookup("root-thread") is None
    call.assert_not_called()
