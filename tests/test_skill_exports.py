"""Public entry selection is independent from process worker skills."""
from pathlib import Path

import pytest

from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump


def make_package(tmp_path, exports):
    package = tmp_path / "package"
    package.mkdir()
    manifest = {
        "format_version": 1, "id": "entries", "version": "0.1.0", "exports": exports,
        "instructions": ["rules.md"],
        "process": {"initial": "work", "states": {
            "work": {"skills": ["hidden", "shared"], "actions": {"publish": {"to": "done"}}},
            "done": {"skills": [], "actions": {}},
        }},
    }
    (package / "extension.yaml").write_text(dump(manifest))
    (package / "rules.md").write_text("COMMON_RULES")
    for name in ("first", "second", "hidden", "shared"):
        folder = package / "skills" / name
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: Description of {name}.\n---\nBODY_{name}")
    return package


def test_entries_do_not_determine_worker_stage(tmp_path):
    package = make_package(tmp_path, ["first", "second", "shared"])
    engine = Engine(tmp_path / "workspace", create=True)
    try:
        engine.call("extension.install", {"path": str(package)})
        instance = tmp_path / "instance.yaml"
        instance.write_text(dump({"format_version": 1, "id": "project", "extension": "entries@0.1.0",
                                  "connections": {"helper": {"extension": "entries@0.1.0"}}}))
        engine.call("instance.register", {"path": str(instance)})
        discovery = engine.call("instance.context", {"instance": "project"})
        assert discovery["entries"] == {name: f"Description of {name}." for name in ("first", "second", "shared")}
        assert discovery["connections"]["helper"]["entries"] == discovery["entries"]
        assert "BODY_" not in dump(discovery)
        brief = engine.call("extension.describe", {"extension": "entries@0.1.0"})
        assert "BODY_" not in dump(brief)
        for name in ("first", "second"):
            card = engine.call("connection.describe", {"instance": "project", "connection": "helper", "skill": name})
            assert f"BODY_{name}" in dump(card)
            assert "BODY_hidden" not in dump(card) and "BODY_shared" not in dump(card)
        with pytest.raises(FlowError):
            engine.call("run.start", {"instance": "project"})
        with pytest.raises(FlowError):
            engine.call("run.start", {"instance": "project", "skill": "hidden"})
        parent = engine.call("run.start", {"instance": "project", "skill": "first"})
        assert parent["entry_skill"] == "first" and parent["state"] == "work"
        called = engine.call("run.call", {"run": parent["id"], "revision": 1, "connection": "helper", "skill": "second"})
        assert "BODY_hidden" not in dump(called) and "BODY_shared" not in dump(called)
        child_id = called["child"]["id"]
        engine.close()
        engine = Engine(tmp_path / "workspace")
        context = engine.call("run.context", {"run": child_id})
        assert context["run"]["entry_skill"] == "second" and context["run"]["state"] == "work"
        text = dump(context["instructions"])
        assert "COMMON_RULES" in text and "BODY_hidden" in text and "BODY_shared" in text
        assert "BODY_first" not in text and "BODY_second" not in text
        completed = engine.call("run.advance", {"run": child_id, "revision": 1, "action": "publish"})
        terminal = engine.call("run.context", {"run": child_id})
        assert completed["status"] == "completed"
        assert len(terminal["instructions"]) == 1
    finally:
        engine.close()


def test_zero_exports_allows_direct_start_but_not_external_call(tmp_path):
    package = make_package(tmp_path, [])
    engine = Engine(tmp_path / "workspace", create=True)
    try:
        engine.call("extension.install", {"path": str(package)})
        config = tmp_path / "instance.yaml"
        config.write_text(dump({"format_version": 1, "id": "project", "extension": "entries@0.1.0",
                                "connections": {"private": {"extension": "entries@0.1.0"}}}))
        engine.call("instance.register", {"path": str(config)})
        parent = engine.call("run.start", {"instance": "project"})
        assert "entry_skill" not in parent
        assert engine.call("run.start", {"extension": "entries@0.1.0"})["state"] == "work"
        with pytest.raises(FlowError, match="no exported"):
            engine.call("run.call", {"run": parent["id"], "revision": 1, "connection": "private"})
        assert engine.call("run.context", {"run": parent["id"]})["run"]["revision"] == 1
    finally:
        engine.close()
