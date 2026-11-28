from pathlib import Path
import shutil
import sqlite3

import pytest

from flowkit import instance_create, packages
from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump, load


@pytest.fixture
def engine(tmp_path):
    instance_engine = Engine(tmp_path / "workspace", create=True)
    yield instance_engine
    instance_engine.close()


def install(engine, tmp_path, config, *, worker=True):
    source = tmp_path / "extension"
    shutil.copytree(Path(__file__).parent / "fixtures/extensions/research", source)
    manifest = source / "extension.yaml"
    manifest.write_text(dump({**load(manifest.read_text()), "instance_template": "instance/"}))
    template = source / "instance"
    template.mkdir()
    (template / "instance.yaml").write_text(config)
    if worker:
        (template / "worker.md").write_text("Work on {{instance_id}} using {{project}}.")
    package = engine.call("extension.install", {"path": str(source)})["package"]
    shutil.rmtree(source)
    return package


def test_create_from_snapshot_and_replay(engine, tmp_path):
    extension = install(engine, tmp_path, """id: '{{instance_id}}'
extension: {{extension}}
instructions: worker.md
parameters:
  agent:
    model: '{{project}}'
    effort: medium
""")
    target = tmp_path / "area" / "new instance"
    project = tmp_path / "project: 'really' # [2026]\nsecondary"
    arguments = {"id": "True", "extension": extension, "path": str(target), "project": str(project)}
    created = engine.call("instance.create", arguments, request_id="create-from-snapshot")
    assert created == {"id": "True", "config_path": str(target / "instance.yaml")}
    context = engine.call("instance.context", {"instance": "True"})
    assert context["configuration"]["parameters"]["agent"]["model"] == str(project)
    assert context["configuration"]["extension"] == extension
    assert context["instructions"][-1]["text"] == f"Work on True using {project}."
    (target / "worker.md").write_text("A user edit")
    assert engine.call("instance.create", arguments, request_id="create-from-snapshot") == created
    with pytest.raises(FlowError, match="already registered"):
        engine.call("instance.create", {**arguments, "path": str(tmp_path / "unrelated")})
    assert (target / "worker.md").read_text() == "A user edit"


def test_invalid_instance_leaves_no_directory_or_registration(engine, tmp_path):
    extension = install(engine, tmp_path, "instructions: missing.md\n", worker=False)
    target = tmp_path / "new parent" / "instance"
    args = {"id": "invalid", "extension": extension, "path": str(target)}
    with pytest.raises(OSError, match="missing.md"):
        engine.call("instance.create", args, request_id="retryable")
    assert not target.parent.exists()
    assert engine.store.find("instance", "invalid") is None
    core = packages.bundled_core()["id"]
    assert engine.call("instance.create", {**args, "extension": core}, request_id="retryable")["id"] == "invalid"


def test_creation_never_overwrites_concurrent_destination(engine, tmp_path, monkeypatch):
    target = tmp_path / "instance"
    publish = instance_create.publish

    def compete(stage, destination):
        destination.mkdir()
        publish(stage, destination)

    monkeypatch.setattr(instance_create, "publish", compete)
    args = {"id": "competing", "extension": packages.bundled_core()["id"], "path": str(target)}
    with pytest.raises(FlowError, match="already exists"):
        engine.call("instance.create", args)
    assert target.is_dir() and not list(target.iterdir())
    assert engine.store.find("instance", "competing") is None
    (target / "personal.txt").write_text("Keep this")
    with pytest.raises(FlowError, match="already exists"):
        engine.call("instance.create", args)
    assert (target / "personal.txt").read_text() == "Keep this"


def test_failed_request_write_rolls_back_publication(engine, tmp_path):
    engine.store.db.execute("""CREATE TRIGGER fail_request BEFORE INSERT ON requests
        BEGIN SELECT RAISE(ABORT, 'failed to record request'); END""")
    target = tmp_path / "instance"
    args = {"id": "rollback", "extension": packages.bundled_core()["id"], "path": str(target)}
    with pytest.raises(sqlite3.IntegrityError, match="failed to record request"):
        engine.call("instance.create", args, request_id="rollback")
    assert not target.exists()
    assert engine.store.find("instance", "rollback") is None
    engine.store.db.execute("DROP TRIGGER fail_request")
    assert engine.call("instance.create", args, request_id="rollback")["id"] == "rollback"
