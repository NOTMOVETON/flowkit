"""Read and navigate exact project revisions without importing the snapshot."""
import shutil
from pathlib import Path

import pytest

from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump, load


PORTAL = Path(__file__).resolve().parents[1] / "examples" / "portal"
QUESTION = "2062347f-4ca5-48d0-80f0-6504530325ca"
DECISION = "75810771-3699-4921-ac80-8d5b3415163d"


def test_read_and_graph_registered_materials(tmp_path):
    project = tmp_path / "portal"
    shutil.copytree(PORTAL, project)
    engine = Engine(tmp_path / "workspace", create=True)
    try:
        engine.call("extension.install", {"path": str(project / "extension")})
        engine.call("instance.register", {"path": str(project / "instance.yaml")})
        question = {"instance": "portal", "id": QUESTION, "revision": 1}
        decision = {**question, "id": DECISION}
        original = engine.call("material.get", question)
        assert original["header"]["id"] == QUESTION
        outgoing = engine.call("graph", decision)
        incoming = engine.call("graph", {**question, "direction": "incoming"})
        for edges in (outgoing["edges"], incoming["edges"]):
            assert any(edge["source"]["id"] == DECISION and edge["target"]["id"] == QUESTION for edge in edges)
        assert engine.store.materials() == []

        original_path = project / original["path"]
        archive = project / "archive" / QUESTION / "v1"
        archive.mkdir(parents=True)
        shutil.copyfile(original_path, archive / original_path.name)
        current_header = {**original["header"], "version": 2}
        original_path.write_text("---\n" + dump(current_header) + "---\n\nRevised question.\n")
        map_file = project / "map.yaml"
        document = load(map_file.read_text())
        entry = next(item for item in document["files"] if item["path"] == original["path"])
        entry["note"]["version"] = 2
        map_file.write_text(dump(document))

        assert engine.call("material.get", question)["markdown"] == original["markdown"]
        assert engine.call("material.get", {**question, "revision": 2})["header"]["version"] == 2
        with pytest.raises(FlowError, match="Unknown material revision"):
            engine.call("material.get", {**question, "revision": 3})
        with pytest.raises(FlowError):
            engine.call("material.get", {**question, "id": "../outside"})

        entry["path"] = "../outside.md"
        map_file.write_text(dump(document))
        with pytest.raises(FlowError, match="Unsafe"):
            engine.call("material.get", {**question, "revision": 2})
    finally:
        engine.close()
