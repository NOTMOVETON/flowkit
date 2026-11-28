from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

import pytest

from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.storage import digest
from flowkit.yamlio import dump, load


ROOT = Path(__file__).resolve().parents[1]


def write_yaml(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump(value), encoding="utf-8")
    return str(path)


def note(path, note_type, title, body, **fields):
    header = {"type": note_type, "title": title, **fields}
    path.write_text("---\n" + dump(header) + "---\n\n" + body + "\n", encoding="utf-8")
    return str(path)


def ref(material):
    return {"id": material["id"], "revision": material["revision"]}


@pytest.fixture
def env(tmp_path):
    engine = Engine(tmp_path / "workspace", create=True)
    yield engine, tmp_path
    engine.close()


def install(engine, name):
    return engine.call("extension.install", {"path": str(ROOT / "tests/fixtures/extensions" / name)})


def instance(engine, tmp_path, name, extension, **options):
    path = write_yaml(tmp_path / f"{name}.yaml", {
        "format_version": 1, "id": name, "extension": f"{extension}@0.1.0", **options,
    })
    engine.call("instance.register", {"path": path})
    return Path(path)


def test_independent_install_dynamic_connection_and_restart(env):
    engine, tmp_path = env
    install(engine, "discussion")
    config_path = instance(engine, tmp_path, "project", "discussion")
    parent = engine.call("run.start", {"instance": "project", "input": {"topic": "Choose storage"}})
    before = engine.call("run.context", {"run": parent["id"]})
    assert before["connections"] == {}
    assert "research" not in dump(before)

    install(engine, "research")
    standalone = engine.call("run.start", {"extension": "research@0.1.0", "input": {"question": "What is known?"}})
    assert standalone["instance"] is None
    assert engine.call("run.context", {"run": parent["id"]})["connections"] == {}

    private = tmp_path / "worker.md"
    private.write_text("WORKER_PRIVATE_RULE", encoding="utf-8")
    caller = tmp_path / "caller.md"
    caller.write_text("CALLER_LOCAL_RULE", encoding="utf-8")
    output_schema = {"type": "object", "properties": {"verdict": {"type": "string"}},
                     "required": ["verdict"], "additionalProperties": False}
    write_yaml(tmp_path / "output.yaml", output_schema)
    config = load(config_path.read_text())
    config["connections"] = {"investigator": {
        "extension": "research@0.1.0", "parameters": {"output_format": "output.yaml"},
        "instructions": {"caller": "caller.md", "worker": "worker.md"},
    }}
    write_yaml(config_path, config)

    # A fresh process/session sees the changed connection without recreating the discussion.
    fresh = Engine(engine.store.root)
    try:
        discovery = fresh.call("run.context", {"run": parent["id"]})
        assert discovery["connections"]["investigator"]["when"]
        assert "output_schema" not in discovery["connections"]["investigator"]
        assert "WORKER_PRIVATE_RULE" not in dump(discovery)
        description = fresh.call("connection.describe", {"instance": "project", "connection": "investigator"})
        assert description["output_schema"] == output_schema
        assert "CALLER_LOCAL_RULE" in dump(description)
        assert "WORKER_PRIVATE_RULE" not in dump(description)

        input_path = write_yaml(tmp_path / "question.yaml", {"question": "Which option fits?"})
        request = {"run": parent["id"], "revision": parent["revision"], "connection": "investigator", "input_file": input_path}
        handoff = fresh.call("run.call", request, request_id="delegate-once")
        assert "WORKER_PRIVATE_RULE" not in dump(handoff)
        assert handoff["parent"]["status"] == "waiting"
        child_id = handoff["child"]["id"]
        assert fresh.call("run.call", request, request_id="delegate-once") == handoff
        with pytest.raises(FlowError, match="Stale"):
            fresh.call("run.call", request)
        with pytest.raises(FlowError, match="waiting"):
            fresh.call("run.advance", {"run": parent["id"], "revision": 2, "action": "complete", "result": {"summary": "done"}})

        # Changed files do not rewrite an in-flight task or its output contract.
        private.write_text("NEW_PRIVATE_RULE", encoding="utf-8")
        write_yaml(tmp_path / "output.yaml", {"type": "string"})
        write_yaml(tmp_path / "question.yaml", {"question": "A different question"})
        worker = fresh.call("run.context", {"run": child_id})
        assert worker["run"]["input"]["question"] == "Which option fits?"
        assert "WORKER_PRIVATE_RULE" in dump(worker)
        assert "NEW_PRIVATE_RULE" not in dump(worker)
        assert "CALLER_LOCAL_RULE" not in dump(worker)
        assert worker["interface"]["output"] == output_schema
        checkpoint = fresh.call("run.checkpoint", {"run": child_id, "revision": 1, "note": "Read source A"})
        assert "CALLER_LOCAL_RULE" not in dump(checkpoint)
        progressed = fresh.call("run.advance", {"run": child_id, "revision": checkpoint["revision"], "action": "synthesize"})
        report = fresh.call("material.add", {"run": child_id, "path": note(tmp_path / "report.md", "research.report", "Report", "Evidence and conclusion")})
        with pytest.raises(FlowError, match="Process result"):
            fresh.call("run.advance", {"run": child_id, "revision": progressed["revision"], "action": "complete", "result": {"summary": "old format"}, "materials": [ref(report)]})
        finished = fresh.call("run.advance", {"run": child_id, "revision": progressed["revision"], "action": "complete", "result": {"verdict": "Use A"}, "materials": [ref(report)]})
        assert finished["status"] == "completed"
        context = fresh.call("run.context", {"run": parent["id"]})
        assert context["run"]["status"] == "active"
        assert context["children"][0]["result"] == {"verdict": "Use A"}
        assert context["children"][0]["materials"] == [ref(report)]
        revised = fresh.call("material.add", {"run": child_id, "path": note(tmp_path / "revised-report.md", "research.report", "Report", "Later clarification", id=report["id"], based_on=1)})
        assert revised["revision"] == 2
        assert fresh.call("run.context", {"run": parent["id"]})["children"][0]["materials"] == [ref(report)]
        assert "Evidence and conclusion" in fresh.call("material.get", ref(report))["markdown"]
    finally:
        fresh.close()


def test_immutable_note_versions_and_exact_graph(env):
    engine, tmp_path = env
    for name in ("library", "research", "discussion"):
        install(engine, name)
    instance(engine, tmp_path, "books", "library")
    instance(engine, tmp_path, "concepts", "discussion")
    first = engine.call("material.add", {"instance": "books", "path": note(tmp_path / "source.md", "library.source", "Source", "Original source", id="source-a")})
    run = engine.call("run.start", {"extension": "research@0.1.0", "input": {"question": "Analyze source"}, "materials": [ref(first)]})
    report = engine.call("material.add", {"run": run["id"], "path": note(tmp_path / "report.md", "research.report", "Report", "Based on original source. [Ordinary link](untracked.md)",
        id="report-a", relations=[{"relation": "based_on", "target": first["id"], "revision": 1}])})
    second = engine.call("material.add", {"instance": "books", "path": note(tmp_path / "changed.md", "library.source", "Source", "Revised source", id="source-a", based_on=1)})
    assert second["revision"] == 2
    assert "Original source" in engine.call("material.get", ref(first))["markdown"]
    assert "Revised source" in engine.call("material.get", ref(second))["markdown"]
    context = engine.call("run.context", {"run": run["id"]})
    assert "Original source" in context["input_materials"][0]["markdown"]
    graph = engine.call("graph", ref(report))
    assert len(graph["edges"]) == 1
    assert graph["edges"][0]["target"] == ref(first)
    assert {item["revision"] for item in graph["nodes"]} == {1}
    assert (engine.store.root / first["path"]).read_text() == engine.call("material.get", ref(first))["markdown"]
    with pytest.raises(FlowError, match="Current revision is 2"):
        engine.call("material.add", {"instance": "books", "path": str(tmp_path / "changed.md")})
    with pytest.raises(FlowError):
        engine.call("material.add", {"instance": "books", "path": note(tmp_path / "bad.md", "library.note", "Bad", "Unpinned", relations=[{"relation": "derived_from", "target": "source-a"}])})
    with pytest.raises(FlowError, match="requires"):
        engine.call("material.get", {"id": "source-a"})


def test_pause_cancel_and_validation_rollback(env):
    engine, tmp_path = env
    install(engine, "research")
    run = engine.call("run.start", {"extension": "research@0.1.0", "input": {"question": "Investigate"}})
    with pytest.raises(FlowError):
        engine.call("run.advance", {"run": run["id"], "revision": 1, "action": "complete", "result": {}})
    assert engine.call("run.get", {"run": run["id"]})["revision"] == 1
    paused = engine.call("run.pause", {"run": run["id"], "revision": 1, "question": "Which source?"})
    resumed = engine.call("run.resume", {"run": run["id"], "revision": paused["revision"], "answer": "Use source A"})
    assert resumed["answer"] == "Use source A"
    cancelled = engine.call("run.cancel", {"run": run["id"], "revision": resumed["revision"], "reason": "User cancelled"})
    assert cancelled["status"] == "cancelled"
    with pytest.raises(FlowError):
        engine.call("run.checkpoint", {"run": run["id"], "revision": cancelled["revision"], "note": "Too late"})


def test_concurrent_checkpoint_is_rejected_without_lost_update(env):
    engine, _ = env
    install(engine, "discussion")
    run = engine.call("run.start", {"extension": "discussion@0.1.0", "input": {"topic": "Concurrency"}})

    def checkpoint(text):
        peer = Engine(engine.store.root)
        try:
            peer.call("run.checkpoint", {"run": run["id"], "revision": 1, "note": text})
            return "saved"
        except FlowError:
            return "stale"
        finally:
            peer.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(checkpoint, ["A", "B"])) == ["saved", "stale"]
    assert engine.call("run.get", {"run": run["id"]})["revision"] == 2


def test_cli_fresh_process_yaml_and_request_replay(tmp_path):
    workspace = tmp_path / "workspace"

    def cli(*args, success=True):
        process = subprocess.run([sys.executable, "-m", "flowkit", "--workspace", str(workspace), "--format", "yaml", *args],
                                 cwd=ROOT, capture_output=True, text=True)
        assert process.returncode == (0 if success else 1), process.stdout + process.stderr
        return load(process.stdout)

    cli("init", str(workspace))
    cli("call", "extension.install", "--args", dump({"path": str(ROOT / "tests/fixtures/extensions/discussion")}))
    request = write_yaml(tmp_path / "start.yaml", {"extension": "discussion@0.1.0", "input": {"topic": "CLI"}})
    first = cli("call", "run.start", "--args", "@" + request, "--request-id", "start-once")["result"]
    assert cli("call", "run.start", "--args", "@" + request, "--request-id", "start-once")["result"] == first
    context_args = ("call", "run.context", "--args", dump({"run": first["id"]}))
    context = cli(*context_args)["result"]
    assert context["input"] == {"topic": "CLI"}
    assert {"run", "history", "configuration_digest", "input_snapshot", "result_snapshot"}.isdisjoint(context)
    assert cli("--full-context", *context_args)["result"]["run"]["id"] == first["id"]
    assert cli("call", "run.context", "--args", "{run: 12}", success=False)["ok"] is False
    assert cli("schema", "run")["ok"]
    assert cli("call", "material.get", "--args", "{id: any, revision: 9223372036854775808}", success=False)["ok"] is False


def test_package_version_is_immutable_and_views_preserve_edits(env):
    import shutil
    engine, tmp_path = env
    package = tmp_path / "package"
    shutil.copytree(ROOT / "tests/fixtures/extensions/discussion", package)
    engine.call("extension.install", {"path": str(package)})
    (package / "caller.md").write_text("Changed instructions", encoding="utf-8")
    with pytest.raises(FlowError, match="different content"):
        engine.call("extension.install", {"path": str(package)})
    view = engine.store.root / ".agents/skills/flowkit-discussion/SKILL.md"
    view.write_text("Local edit", encoding="utf-8")
    synced = engine.call("workspace.sync")
    assert synced["view_errors"]
    assert view.read_text() == "Local edit"
    view.unlink()
    assert engine.call("workspace.sync")["view_errors"] == []


def test_discovery_does_not_read_worker_files_and_preserves_other_connections(env):
    engine, tmp_path = env
    for name in ("research", "discussion"):
        install(engine, name)
    path = instance(engine, tmp_path, "project", "discussion", connections={
        "research": {"extension": "research@0.1.0", "instructions": {"worker": "missing-worker.md"}},
        "unavailable": {"extension": "absent@0.1.0"},
    })
    context = engine.call("instance.context", {"instance": "project"})
    assert context["connections"]["research"]["available"] is True
    assert context["connections"]["unavailable"]["available"] is False
    assert engine.call("connection.describe", {"instance": "project", "connection": "research"})["has_process"]
    run = engine.call("run.start", {"instance": "project", "input": {"topic": "Continue"}})
    with pytest.raises(FileNotFoundError):
        engine.call("run.call", {"run": run["id"], "revision": 1, "connection": "research", "input": {"question": "Q"}})
    assert engine.call("run.context", {"run": run["id"]})["run"]["status"] == "active"
    path.write_text("invalid configuration", encoding="utf-8")
    assert engine.call("run.context", {"run": run["id"]})["run"]["id"] == run["id"]


def test_inline_snapshot_digest_matches_bytes_and_schema_errors_are_actionable(env):
    import shutil
    engine, tmp_path = env
    install(engine, "research")
    run = engine.call("run.start", {"extension": "research@0.1.0", "input": {"question": "First", "purpose": "Second"}})
    stored = engine.call("run.get", {"run": run["id"]})
    assert stored["input_snapshot"]["digest"] == digest(stored["input_snapshot"]["content"])
    package = tmp_path / "bad-provider"
    shutil.copytree(ROOT / "tests/fixtures/extensions/research", package)
    manifest_path = package / "extension.yaml"
    manifest = load(manifest_path.read_text())
    manifest["version"] = "0.2.0"
    manifest["interface"]["input"] = {"$ref": "#/$defs/missing"}
    write_yaml(manifest_path, manifest)
    engine.call("extension.install", {"path": str(package)})
    with pytest.raises(FlowError, match="unresolved schema reference"):
        engine.call("run.start", {"extension": "research@0.2.0", "input": {"question": "Q"}})


def test_parallel_workspace_initialization(tmp_path):
    def initialize(_):
        engine = Engine(tmp_path / "shared", create=True)
        engine.close()
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(initialize, range(12)))
    engine = Engine(tmp_path / "shared")
    try:
        assert engine.store.db.execute("SELECT COUNT(*) FROM meta").fetchone()[0] == 1
    finally:
        engine.close()


def test_compact_package_open_input_and_result(env):
    engine, tmp_path = env
    package = tmp_path / "compact"
    write_yaml(package / "extension.yaml", {
        "format_version": 1, "id": "compact", "version": "0.1.0",
        "skill": "compact/SKILL.md", "caller_instructions": "caller.md",
        "process": "process.yaml", "material_types": "ontology.yaml",
    })
    write_yaml(package / "process.yaml", {
        "initial": "discuss", "states": {
            "discuss": {"instructions": "worker.md", "actions": {
                "complete": {"to": "done", "complete": True}}},
            "done": {"instructions": "worker.md", "actions": {}},
        },
    })
    write_yaml(package / "ontology.yaml", {"compact.note": {"relations": {}}})
    (package / "compact").mkdir()
    (package / "compact/SKILL.md").write_text("---\nname: compact\ndescription: Discuss requests.\n---\nPRIVATE_SKILL_BODY", encoding="utf-8")
    (package / "worker.md").write_text("PRIVATE_STAGE_BODY", encoding="utf-8")
    (package / "caller.md").write_text("Send any text.", encoding="utf-8")
    engine.call("extension.install", {"path": str(package)})
    listed = engine.call("extension.list")["extensions"]
    assert listed == [{"id": "core@0.1.1", "description": "core"},
                      {"id": "core@0.1.2", "description": "core"},
                      {"id": "core@0.1.3", "description": "core"},
                      {"id": "core@0.1.4", "description": "core"},
                      {"id": "core@0.1.5", "description": "core"},
                      {"id": "compact@0.1.0", "description": "Discuss requests."}]
    described = engine.call("extension.describe", {"extension": "compact@0.1.0"})
    assert described["description"] == "Discuss requests."
    assert "when" not in described
    assert "PRIVATE_SKILL_BODY" not in dump(described)
    assert "PRIVATE_STAGE_BODY" not in dump(described)
    instance(engine, tmp_path, "compact-caller", "compact", connections={
        "helper": {"extension": "compact@0.1.0"},
    })
    discovery = engine.call("instance.context", {"instance": "compact-caller"})["connections"]["helper"]
    assert discovery["description"] == "Discuss requests."
    assert "when" not in discovery
    assert "PRIVATE_SKILL_BODY" not in dump(discovery)
    assert "PRIVATE_STAGE_BODY" not in dump(discovery)
    assert "Send any text." not in dump(discovery)
    config_path = instance(engine, tmp_path, "compact-project", "compact")
    assert engine.call("instance.context", {"instance": "compact-project"})["instance_directory"] == str(tmp_path)

    run = engine.call("run.start", {"instance": "compact-project"})
    assert run["input"] is None
    assert engine.store.get("run", run["id"])["input_snapshot"]["digest"] == digest(dump(None))
    # Existing runs retain their captured contract and registered directory if the config disappears.
    config_path.unlink()
    context = engine.call("run.context", {"run": run["id"]})
    assert context["instance_directory"] == str(tmp_path)
    assert context["connections"]["_configuration"]["available"] is False
    material = engine.call("material.add", {"path": note(
        tmp_path / "answer.md", "compact.note", "Answer", "The decision"), "run": run["id"]})
    done = engine.call("run.advance", {"run": run["id"], "revision": 1,
                                       "action": "complete", "materials": [ref(material)]})
    assert done["result"] is None
    assert done["result_materials"] == [ref(material)]
    assert engine.store.get("run", run["id"])["result_snapshot"]["digest"] == digest(dump(None))

    markdown = "# Request\n\nOrdinary Markdown: [link](https://example.org)\n---\nKeep this text.\n"
    for suffix in (".md", ".markdown"):
        path = tmp_path / ("request" + suffix)
        path.write_text(markdown, encoding="utf-8")
        run = engine.call("run.start", {"extension": "compact@0.1.0", "input_file": str(path)})
        assert run["input"] == markdown
        done = engine.call("run.advance", {"run": run["id"], "revision": 1,
                                           "action": "complete", "result_file": str(path)})
        assert done["result"] == markdown
        assert engine.store.get("run", run["id"])["result_snapshot"]["content"] == markdown
    for value in ("Discuss a plain sentence", {"topic": ["A", "B"]}):
        run = engine.call("run.start", {"extension": "compact@0.1.0", "input": value})
        assert run["input"] == value
        done = engine.call("run.advance", {"run": run["id"], "revision": 1,
                                           "action": "complete", "result": value})
        assert done["result"] == value
    yaml_path = write_yaml(tmp_path / "request.yaml", {"topic": "YAML remains structured"})
    run = engine.call("run.start", {"extension": "compact@0.1.0", "input_file": yaml_path})
    assert run["input"] == {"topic": "YAML remains structured"}
    with pytest.raises(FlowError, match="exactly one"):
        engine.call("run.start", {"extension": "compact@0.1.0", "input": "both", "input_file": yaml_path})


def test_common_stage_instructions_and_live_instance_files(env):
    import shutil

    engine, tmp_path = env
    package = tmp_path / "provider"
    shutil.copytree(ROOT / "tests/fixtures/extensions/research", package)
    manifest_path = package / "extension.yaml"
    manifest = load(manifest_path.read_text())
    manifest["instructions"] = ["common.md", "common.md"]
    write_yaml(manifest_path, manifest)
    (package / "common.md").write_text("COMMON_WORKER", encoding="utf-8")
    (package / "caller.md").write_text("CALLER_ONLY", encoding="utf-8")
    (package / "instructions/gather.md").write_text("GATHER_ONLY", encoding="utf-8")
    (package / "instructions/synthesize.md").write_text("SYNTHESIZE_ONLY", encoding="utf-8")
    engine.call("extension.install", {"path": str(package)})
    (tmp_path / "local.md").write_text("INSTANCE_INSTRUCTION", encoding="utf-8")
    state = tmp_path / "state.yaml"
    state.write_text("private_state: FIRST", encoding="utf-8")
    config_path = instance(engine, tmp_path, "research-project", "research",
                           instructions="local.md", context_files=["state.yaml", "missing.yaml"])
    context = engine.call("instance.context", {"instance": "research-project"})
    instructions = dump(context["instructions"])
    assert instructions.count("COMMON_WORKER") == 1
    assert "INSTANCE_INSTRUCTION" in instructions
    assert "GATHER_ONLY" not in instructions and "SYNTHESIZE_ONLY" not in instructions
    assert "private_state" not in instructions
    assert context["instance_files"][0] == {"source": str(state), "text": "private_state: FIRST", "available": True}
    assert context["instance_files"][1]["available"] is False
    assert context["instance_files"][1]["error"]

    run = engine.call("run.start", {"instance": "research-project", "input": {"question": "Q"}})
    context = engine.call("run.context", {"run": run["id"]})
    instructions = dump(context["instructions"])
    assert "COMMON_WORKER" in instructions and "GATHER_ONLY" in instructions
    assert "SYNTHESIZE_ONLY" not in instructions and "CALLER_ONLY" not in instructions
    state.write_text("private_state: SECOND", encoding="utf-8")
    context = engine.call("run.context", {"run": run["id"]})
    assert context["instance_files"][0]["text"] == "private_state: SECOND"
    advanced = engine.call("run.advance", {"run": run["id"], "revision": 1, "action": "synthesize"})
    instructions = dump(engine.call("run.context", {"run": run["id"]})["instructions"])
    assert "COMMON_WORKER" in instructions and "SYNTHESIZE_ONLY" in instructions
    assert "GATHER_ONLY" not in instructions
    state.unlink()
    assert engine.call("run.context", {"run": run["id"]})["instance_files"][0]["available"] is False

    install(engine, "discussion")
    instance(engine, tmp_path, "caller", "discussion", connections={
        "research": {"instance": "research-project"},
        "standalone": {"extension": "research@0.1.0"},
    })
    parent = engine.call("run.start", {"instance": "caller", "input": {"topic": "Delegate"}})
    parent_context = engine.call("run.context", {"run": parent["id"]})
    assert parent_context["instance_files"] == []
    assert "private_state" not in dump(parent_context["connections"])
    description = engine.call("connection.describe", {"instance": "caller", "connection": "research"})
    assert "CALLER_ONLY" in dump(description["instructions"])
    assert "COMMON_WORKER" not in dump(description["instructions"])
    assert "INSTANCE_INSTRUCTION" not in dump(description)
    assert "instance_files" not in description
    handoff = engine.call("run.call", {"run": parent["id"], "revision": 1,
                                       "connection": "standalone", "input": {"question": "Q"}})
    child_context = engine.call("run.context", {"run": handoff["child"]["id"]})
    assert child_context["instance_files"] == []
    assert child_context["instance_directory"] is None
    config_path.write_text("invalid: config", encoding="utf-8")
    context = engine.call("run.context", {"run": advanced["id"]})
    assert context["run"]["state"] == "synthesize"
    assert context["instance_files"][0]["available"] is False


@pytest.mark.parametrize("name", ["../outside.yaml", "/tmp/outside.yaml"])
def test_instance_context_files_reject_escaping_paths(env, name):
    engine, tmp_path = env
    install(engine, "discussion")
    with pytest.raises(FlowError, match="Instance configuration"):
        instance(engine, tmp_path, "unsafe", "discussion", context_files=[name])


def test_instance_context_files_reject_external_symlink(env):
    engine, tmp_path = env
    install(engine, "discussion")
    directory = tmp_path / "project"
    directory.mkdir()
    outside = tmp_path / "secret.yaml"
    outside.write_text("OUTSIDE_SECRET", encoding="utf-8")
    (directory / "state.yaml").symlink_to(outside)
    instance(engine, directory, "project", "discussion", context_files=["state.yaml"])
    context = engine.call("instance.context", {"instance": "project"})
    assert context["instance_files"][0]["available"] is False
    assert "outside" in context["instance_files"][0]["error"]
    assert "OUTSIDE_SECRET" not in dump(context)


def test_instance_context_file_glob_tracks_active_children(env):
    engine, tmp_path = env
    install(engine, "discussion")
    states = tmp_path / "state"
    states.mkdir()
    (states / "archive").mkdir()
    (states / "archive/old.yaml").write_text("ARCHIVED", encoding="utf-8")
    (states / "notes.md").write_text("UNRELATED", encoding="utf-8")
    instance(engine, tmp_path, "project", "discussion", context_files=["state/*.yaml"])
    run = engine.call("run.start", {"instance": "project", "input": {"topic": "Children"}})
    assert engine.call("run.context", {"run": run["id"]})["instance_files"] == []
    for name in ("research-07.yaml", "discussion-02.yaml"):
        (states / name).write_text(name, encoding="utf-8")
    context = engine.call("run.context", {"run": run["id"]})
    assert [item["text"] for item in context["instance_files"]] == ["discussion-02.yaml", "research-07.yaml"]
    (states / "research-07.yaml").unlink()
    assert [item["text"] for item in engine.call("instance.context", {"instance": "project"})["instance_files"]] == ["discussion-02.yaml"]
    outside = tmp_path.parent / (tmp_path.name + "-outside.yaml")
    outside.write_text("EXTERNAL", encoding="utf-8")
    try:
        (states / "escape.yaml").symlink_to(outside)
        files = engine.call("run.context", {"run": run["id"]})["instance_files"]
        assert files[1]["available"] is False
        assert "EXTERNAL" not in dump(files)
    finally:
        outside.unlink()


@pytest.mark.parametrize("pattern", ["**/*.yaml", "state/*/*.yaml", "state/?.yaml", "state/[ab].yaml"])
def test_instance_context_files_reject_recursive_or_complex_globs(env, pattern):
    engine, tmp_path = env
    install(engine, "discussion")
    with pytest.raises(FlowError, match="Instance configuration"):
        instance(engine, tmp_path, "unsafe", "discussion", context_files=[pattern])


@pytest.mark.parametrize("legacy", [False, True])
def test_public_skill_caller_and_worker_instruction_layers(env, legacy):
    engine, tmp_path = env
    package = tmp_path / "provider"
    manifest = {
        "format_version": 1, "id": "public", "version": "0.1.0",
        "skill": "public/SKILL.md", "instructions": ["common.md"],
        "process": {"initial": "work", "states": {
            "work": {"instructions": "stage.md", "actions": {
                "complete": {"to": "done", "complete": True}}},
            "done": {"instructions": "stage.md", "actions": {}},
        }},
    }
    if legacy:
        manifest["caller_instructions"] = "caller.md"
    write_yaml(package / "extension.yaml", manifest)
    (package / "public").mkdir()
    public_text = "---\nname: public\ndescription: Public entry.\n---\nPUBLIC_LAUNCH_INSTRUCTION"
    (package / "public/SKILL.md").write_text(public_text, encoding="utf-8")
    for name, text in {"caller.md": "LEGACY_CALLER", "common.md": "COMMON_WORKER",
                       "stage.md": "CURRENT_STAGE"}.items():
        (package / name).write_text(text, encoding="utf-8")
    engine.call("extension.install", {"path": str(package)})
    stored = engine.store.get("package", "public@0.1.0")
    assert ("caller_instructions" in stored["manifest"]) is legacy
    card = engine.call("extension.describe", {"extension": "public@0.1.0"})
    expected = "LEGACY_CALLER" if legacy else public_text
    expected_path = "caller.md" if legacy else "public/SKILL.md"
    assert card["instructions"] == [{"source": f"public@0.1.0/{expected_path}", "text": expected}]
    assert "COMMON_WORKER" not in dump(card) and "CURRENT_STAGE" not in dump(card)

    (tmp_path / "local-caller.md").write_text("LOCAL_CALLER", encoding="utf-8")
    (tmp_path / "local-worker.md").write_text("LOCAL_WORKER", encoding="utf-8")
    instance(engine, tmp_path, "public-project", "public", instructions="local-worker.md", connections={
        "self": {"extension": "public@0.1.0", "instructions": {
            "caller": "local-caller.md", "worker": "local-worker.md"}},
    })
    described = engine.call("connection.describe", {"instance": "public-project", "connection": "self"})
    assert described["instructions"][0] == card["instructions"][0]
    assert described["instructions"][1]["text"] == "LOCAL_CALLER"
    assert "LOCAL_WORKER" not in dump(described)
    assert "COMMON_WORKER" not in dump(described) and "CURRENT_STAGE" not in dump(described)
    context = engine.call("instance.context", {"instance": "public-project"})
    assert [item["text"] for item in context["instructions"]] == [public_text, "COMMON_WORKER", "LOCAL_WORKER"]
    run = engine.call("run.start", {"instance": "public-project"})
    context = engine.call("run.context", {"run": run["id"]})
    expected_worker = ["COMMON_WORKER", "CURRENT_STAGE", "LOCAL_WORKER"]
    if legacy:
        expected_worker.insert(0, public_text)
    assert [item["text"] for item in context["instructions"]] == expected_worker
    assert "LOCAL_CALLER" not in dump(context["instructions"])
    assert "LEGACY_CALLER" not in dump(context["instructions"])


@pytest.mark.parametrize("caller", ["", None, "missing.md", "../caller.md", "/caller.md"])
def test_explicit_caller_instruction_validation_is_preserved(env, caller):
    engine, tmp_path = env
    package = tmp_path / "invalid"
    write_yaml(package / "extension.yaml", {
        "format_version": 1, "id": "invalid", "version": "0.1.0",
        "skill": "invalid/SKILL.md", "caller_instructions": caller,
    })
    (package / "invalid").mkdir()
    (package / "invalid/SKILL.md").write_text(
        "---\nname: invalid\ndescription: Invalid caller test.\n---\nPublic", encoding="utf-8")
    with pytest.raises(FlowError, match="Extension|Missing or unsafe package resource"):
        engine.call("extension.install", {"path": str(package)})


@pytest.mark.parametrize("complete, invalid_next", [(None, False), (False, False), (True, False), (None, True)])
def test_transition_completion_follows_target_state(env, complete, invalid_next):
    engine, tmp_path = env
    package = tmp_path / "transitions"
    finish = {"to": "done"}
    if complete is not None:
        finish["complete"] = complete
    next_action = {"to": "synthesize"}
    if invalid_next:
        next_action["complete"] = True
    write_yaml(package / "extension.yaml", {
        "format_version": 1, "id": "transitions", "version": "0.1.0",
        "skill": "transitions/SKILL.md",
        "interface": {"output": {"type": "object", "required": ["answer"]}},
        "process": {"initial": "gather", "states": {
            "gather": {"instructions": "worker.md", "actions": {"next": next_action}},
            "synthesize": {"instructions": "worker.md", "actions": {
                "revisit": {"to": "gather"}, "publish": finish}},
            "done": {"instructions": "worker.md", "actions": {}},
        }},
    })
    (package / "transitions").mkdir()
    (package / "transitions/SKILL.md").write_text(
        "---\nname: transitions\ndescription: Check terminal transitions.\n---\nWork", encoding="utf-8")
    (package / "worker.md").write_text("Work", encoding="utf-8")
    if complete is False or invalid_next:
        with pytest.raises(FlowError, match="Completion actions must target terminal states"):
            engine.call("extension.install", {"path": str(package)})
        return
    engine.call("extension.install", {"path": str(package)})
    run = engine.call("run.start", {"extension": "transitions@0.1.0"})
    run = engine.call("run.advance", {"run": run["id"], "revision": run["revision"], "action": "next"})
    with pytest.raises(FlowError, match="Result fields are only accepted"):
        engine.call("run.advance", {"run": run["id"], "revision": run["revision"], "action": "revisit", "result": {}})
    run = engine.call("run.advance", {"run": run["id"], "revision": run["revision"], "action": "revisit"})
    assert run["status"] == "active" and run["state"] == "gather" and run["result"] is None
    run = engine.call("run.advance", {"run": run["id"], "revision": run["revision"], "action": "next"})
    with pytest.raises(FlowError, match="Process result"):
        engine.call("run.advance", {"run": run["id"], "revision": run["revision"], "action": "publish", "result": {}})
    run = engine.call("run.advance", {"run": run["id"], "revision": run["revision"], "action": "publish", "result": {"answer": "Done"}})
    assert run["status"] == "completed" and run["result"] == {"answer": "Done"}
