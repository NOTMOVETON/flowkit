"""Exercise the installed adapter payload without the checkout on the import path."""

import json
from pathlib import Path
import shutil
import subprocess

import pytest

from flowkit.codex import cli, stage
from flowkit.engine.packages import install_package, trust_package
from flowkit.engine.services import SessionStore


@pytest.fixture
def installed(tmp_path, monkeypatch):
    home = tmp_path / "Jane's home"
    home.mkdir()
    config = home / "settings for FlowKit"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    market = tmp_path / "local marketplace"
    stage.build(market)
    plugin = tmp_path / "installed plugin"
    shutil.copytree(market / "plugins/flowkit", plugin)
    shutil.rmtree(market)
    # A hostile current directory must not shadow the adapter or enter sys.path.
    cwd = tmp_path / "unrelated project"
    cwd.mkdir()
    (cwd / "flowkit.py").write_text("raise RuntimeError('imported a shadow copy')\n")
    env = {"HOME": str(home), "PATH": "/usr/bin:/bin", "PYTHONPATH": str(cwd)}

    def invoke(verb, *args, messages=(), override=None):
        completed = subprocess.run(
            [plugin / "scripts/launch.sh", verb, *args],
            env=env | (override or {}), cwd=cwd, timeout=15, check=True, text=True,
            input="".join(json.dumps(message) + "\n" for message in messages),
            capture_output=True,
        )
        assert not completed.stderr
        return [json.loads(line) for line in completed.stdout.splitlines()]

    return invoke, plugin


def _call(invoke, thread, name, **args):
    message = {
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": name, "_meta": {"sessionId": "main", "threadId": thread}, "arguments": args},
    }
    reply, = invoke("serve", messages=[message])
    assert "error" not in reply, reply
    return reply["result"]["structuredContent"]


def test_staged_adapter_is_self_contained_and_binds_the_staging_profile(installed, example_root, tmp_path):
    invoke, plugin = installed
    assert (plugin / "runtime/flowkit/engine/bundled/core-1.0.0/extension.yaml").is_file()
    assert (plugin / "skills/flowkit/SKILL.md").is_file()
    assert not list(plugin.rglob("__pycache__"))
    assert not list(plugin.rglob("direct_url.json"))
    assert not list(plugin.rglob(".venv"))
    assert not (plugin / "runtime/flowkit/runtime/cli.py").exists()
    assert invoke("status") == [{"ok": True, "projects": []}]
    assert invoke("activate", example_root) == [{"ok": True, "project": str(example_root)}]
    assert invoke("status") == [{"ok": True, "projects": [str(example_root)]}]
    # Codex may omit XDG_CONFIG_HOME for MCP. Restoring it cannot cross a home
    # boundary; an explicitly selected alternative also has precedence.
    for override in ({"HOME": str(tmp_path / "other")}, {"XDG_CONFIG_HOME": str(tmp_path / "other")}):
        assert invoke("status", override=override) == [{"ok": True, "projects": []}]
    assert invoke("deactivate", example_root) == [{"ok": True, "project": str(example_root)}]
    assert invoke("status") == [{"ok": True, "projects": []}]


def test_staged_assignments_do_not_inherit_the_callers_context(installed, example_root):
    invoke, _ = installed
    invoke("activate", example_root)
    event = {"session_id": "main", "cwd": str(example_root / "docs")}
    main = {**event, "hook_event_name": "SessionStart", "source": "startup"}
    response, = invoke("hook", messages=[main])
    entry = response["hookSpecificOutput"]["additionalContext"]
    assert entry and SessionStore(example_root).received("main")
    for child in ("architect", "researcher"):
        start = {**event, "hook_event_name": "SubagentStart", "agent_id": child}
        response, = invoke("hook", messages=[start])
        bootstrap = response["hookSpecificOutput"]["additionalContext"]
        assert entry not in bootstrap and "assignment_id" in bootstrap
        assert not SessionStore(example_root).received(child)
        identity = _call(invoke, child, "flowkit_identity")
        assert identity == {"ok": True, "session": child, "project": str(example_root)}

    design = _call(
        invoke, "main", "flowkit_assignments_create", child_session="architect",
        address="lab.code.discuss.architecture", inputs={"question": "Choose a design"}, request_id="first",
    )
    assert design["ok"], design
    context = _call(invoke, "architect", "flowkit_open", assignment_id=design["id"])
    assert "Treat this example checkout as read-only" in context["text"]
    assert "Reconcile conflicting records" not in context["text"]
    assert "delivered" not in context
    # Delegated work has no implicit parents eligible for delivery caching.
    assert not SessionStore(example_root).received("architect")
    research = _call(
        invoke, "architect", "flowkit_assignments_create", child_session="researcher",
        parent_id=design["id"], address="lab.research.investigate",
        inputs={"question": "Check the selected fact", "scope": "Assigned source"}, request_id="second",
    )
    assert research["ok"], research
    denied = _call(invoke, "main", "flowkit_open", assignment_id=research["id"])
    assert denied["error"]["code"] == "assignment_forbidden"
    delegated = _call(invoke, "researcher", "flowkit_open", assignment_id=research["id"])
    assert "Check the selected fact" in delegated["text"]
    assert "Reconcile conflicting records" in delegated["text"]
    assert "Treat this example checkout as read-only" not in delegated["text"]
    _call(invoke, "architect", "flowkit_open", address="lab.code.discuss")
    assert SessionStore(example_root).received("architect")
    assert not SessionStore(example_root).received("researcher")
    # Compaction discards the root's delivery history alone. A later direct
    # skill open must include its parents, even if they were seen previously.
    store = SessionStore(example_root)
    before = store.received("main")
    _call(invoke, "main", "flowkit_open", address="lab.code.discuss")
    assert store.received("main") != before
    response, = invoke("hook", messages=[main | {"source": "compact"}])
    assert response["hookSpecificOutput"]["additionalContext"] == entry
    assert store.received("main") == before
    assert store.received("architect")
    assert _call(invoke, "architect", "flowkit_assignments_get", id=design["id"])["ok"]
    invoke("deactivate", example_root)
    revoked = _call(invoke, "researcher", "flowkit_open", assignment_id=research["id"])
    assert revoked["error"]["code"] == "project_required"


def test_repeated_staging_preserves_unknown_and_modified_directories(tmp_path, capsys):
    target = tmp_path / "stable location"
    assert cli.main(["stage", str(target)]) == 0
    assert json.loads(capsys.readouterr().out)["marketplace"] == str(target)
    assert cli.main(["stage", str(target)]) == 1
    assert "new directory" in capsys.readouterr().err
    assert cli.main(["stage", "--refresh", str(target)]) == 0
    manifest = json.loads((target / ".agents/plugins/marketplace.json").read_text())
    assert manifest["name"] == "flowkit-local"
    assert manifest["plugins"][0]["source"]["path"] == "./plugins/flowkit"
    path = target / "keep this file.txt"
    path.write_text("owner edits")
    assert cli.main(["stage", "--refresh", str(target)]) == 1
    assert "modified marketplace" in capsys.readouterr().err
    assert path.read_text() == "owner edits"
    assert not list(tmp_path.glob(".flowkit-build-*"))


def test_staged_tool_executes_only_approved_code_and_preserves_receipts(installed, tmp_path):
    invoke, _ = installed
    root = tmp_path / "operation project"
    root.mkdir()
    source = tmp_path / "progress extension"
    source.mkdir()
    (source / "extension.yaml").write_text("""\
format: 1
id: progress
version: 1.0.0
process: update
operations:
  save:
    description: Save a report.
    handler: save.py
    inputs:
      schema:
        type: object
        additionalProperties: false
        required: [report]
        properties: {report: {type: string}}
    outputs:
      schema:
        type: object
        additionalProperties: false
        required: [ok, mutation, revision, text, delivered]
        properties:
          ok: {const: true}
          mutation: {type: object}
          revision: {type: integer}
          text: {type: string}
          delivered: {type: string}
""")
    (source / "save.py").write_text("""\
import json
import sys
data = json.load(sys.stdin)["inputs"]
print(json.dumps({"result": {"text": "Saved", "delivered": data["report"]}, "state": data}))
""")
    package = install_package(root, source)
    (root / "flowkit.yaml").write_text(
        "format: 1\nentry: [work]\ninstances: {work: {package: progress@1.0.0}}\n"
    )
    invoke("activate", root)
    request = dict(project=str(root), instance="work", operation="save", inputs={"report": "Ready"},
                   request_id="save-1", expected_revision=0)
    assert _call(invoke, "main", "flowkit_call", **request)["error"]["code"] == "untrusted_package"
    trust_package(root, package["ref"], package["digest"])
    result = _call(invoke, "main", "flowkit_call", **request)
    assert result == {"ok": True, "mutation": {"status": "saved"}, "revision": 1,
                      "text": "Saved", "delivered": "Ready"}
    retried = _call(invoke, "main", "flowkit_call", **request)
    assert retried["mutation"]["status"] == "replayed"
    assert retried["revision"] == 1


def test_failed_staging_publishes_nothing(tmp_path, monkeypatch):
    target = tmp_path / "market"
    bad = tmp_path / "bad catalog"
    source, catalog = stage._assets()
    bad.symlink_to(catalog)
    monkeypatch.setattr(stage, "_assets", lambda: (source, bad))
    with pytest.raises(ValueError, match="regular package file"):
        stage.build(target)
    assert not target.exists()
    assert not list(tmp_path.glob(".flowkit-build-*"))


def test_stage_will_not_rewrite_its_own_sources():
    with pytest.raises(ValueError, match="outside"):
        stage.build(Path(stage.__file__).parent / "invalid-copy")
