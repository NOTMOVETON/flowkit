"""Install and bind real snapshots. Exercise corruption, concurrency and rollback."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
import os
import shutil

import pytest

from flowkit.engine.files import dump_yaml, read_yaml
from flowkit.engine.model import EngineError
from flowkit.engine.packages import (
    install_package, list_packages, load_package, load_project, read_package, select_package,
    trust_package, validate_package,
)

EXAMPLES = Path(__file__).resolve().parents[2] / "examples/engine"


@pytest.fixture
def package(tmp_path):
    source = tmp_path / "extension"
    source.mkdir()
    case = read_yaml(EXAMPLES, "packages-cases.yaml")
    (source / "extension.yaml").write_text(dump_yaml(case["extension"]))
    (source / "file.bin").write_bytes(b"\0\xff")
    (source / "instructions").mkdir()
    (source / "instructions/guide.md").write_text("One\n")
    root = tmp_path / "practice root"
    root.mkdir()
    return root, source, case


def test_repeated_install_ignores_local_artifacts_and_captures_nested_bytes(package):
    root, source, _ = package
    for excluded in (".git", ".flowkit", ".env", "__pycache__", "node_modules"):
        (source / excluded).mkdir()
        (source / excluded / "local").write_text("local")
    descriptor = validate_package(source)
    receipt = install_package(root, source)
    assert receipt == {"status": "installed", "ref": "practice@1.0.0", "digest": descriptor.digest}
    assert list_packages(root) == [{"ref": descriptor.ref, "digest": descriptor.digest}]
    installed = load_package(root, descriptor.ref)
    assert installed.root != source
    assert (installed.root / "file.bin").read_bytes() == b"\0\xff"
    assert sorted(p.name for p in installed.root.iterdir()) == ["extension.yaml", "file.bin", "instructions"]
    (source / ".env/local").write_text("changed")
    assert install_package(root, source) == {**receipt, "status": "unchanged"}

    (source / "instructions/guide.md").write_text("Two\n")
    with pytest.raises(EngineError) as conflict:
        install_package(root, source)
    assert conflict.value.code == "package_conflict"
    shutil.rmtree(source)
    assert read_package(load_package(root, installed.ref), "instructions/guide.md") == "One\n"


def test_releases_are_per_project_and_switch_only_one_instance(package, tmp_path):
    root, source, case = package
    other = tmp_path / "other"
    other.mkdir()
    for path in (root, other):
        (path / "flowkit.yaml").write_text(dump_yaml(case["shared"]))
    with pytest.raises(EngineError) as absent:
        load_project(root)
    assert absent.value.code == "package_not_installed"
    install_package(root, source)
    assert list_packages(other) == []
    old = "practice@1.0.0"
    new = "practice@1.1.0"
    manifest = case["extension"]
    manifest["version"] = "1.1.0"
    (source / "extension.yaml").write_text(dump_yaml(manifest))
    install_package(root, source)
    assert {node.package.ref for node in load_project(root).instances.values()} == {old}
    before = (root / "flowkit.yaml").read_bytes()
    select_package(root, "team.study", new, old)
    assert {k: v.package.ref for k, v in load_project(root).instances.items()} == case["cases"][2]["expect"]
    with pytest.raises(EngineError) as conflict:
        select_package(root, "team.study", new, old)
    assert conflict.value.code == "stale_selection"
    select_package(root, "team.study", old, new)
    assert (root / "flowkit.yaml").read_bytes() == before
    assert not (root / ".flowkit/engine/store.sqlite3").exists()
    assert [item["ref"] for item in list_packages(root)] == [old, new]


def test_racing_selections_keep_the_first_matching_release(package):
    root, source, case = package
    (root / "flowkit.yaml").write_text(dump_yaml(case["shared"]))
    for version in ("1.0.0", "1.1.0", "1.2.0"):
        (source / "extension.yaml").write_text(dump_yaml({**case["extension"], "version": version}))
        install_package(root, source)

    def select(ref):
        try:
            return select_package(root, "team.study", ref, "practice@1.0.0")["ref"]
        except EngineError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(select, ["practice@1.1.0", "practice@1.2.0"]))
    project = load_project(root)
    assert sorted(results) == [project.instances["team.study"].package.ref, "stale_selection"]
    assert project.instances["personal.study"].package.ref == "practice@1.0.0"


def test_switch_waits_for_an_operation_and_checks_committed_state(package, monkeypatch):
    from flowkit.engine.api import dispatch
    from flowkit.engine.services import operations

    root, source, case = package
    (root / "flowkit.yaml").write_text(dump_yaml(case["shared"]))
    (source / "save.py").write_text('print(\'{"result": {}, "state": {"progress": "done"}}\')\n')
    manifest = case["extension"]
    manifest["operations"] = {"save": {
        "handler": "save.py", "description": "Save progress.",
        "inputs": {"schema": {"type": "object", "additionalProperties": False}},
        "outputs": {"schema": {
            "type": "object", "additionalProperties": False,
            "properties": {"ok": {"const": True}, "revision": {"type": "integer"},
                           "mutation": {"type": "object"}},
        }},
    }}
    for version in ("1.0.0", "1.1.0", "2.0.0"):
        fields = {} if version == "2.0.0" else {"progress": {"type": "string"}}
        manifest["version"] = version
        manifest["state"] = {"schema": {"type": "object", "additionalProperties": False,
                                        "properties": fields}}
        (source / "extension.yaml").write_text(dump_yaml(manifest))
        receipt = install_package(root, source)
        if version == "1.0.0":
            trust_package(root, receipt["ref"], receipt["digest"])

    original = (root / "flowkit.yaml").read_bytes()
    running, selecting = Event(), Event()
    run_handler = operations.run_handler

    def handler(*args, **kwargs):
        running.set()
        assert selecting.wait(timeout=5)
        return run_handler(*args, **kwargs)

    def switch():
        selecting.set()
        with pytest.raises(EngineError) as failure:
            select_package(root, "team.study", "practice@2.0.0", "practice@1.0.0")
        return failure.value.code

    monkeypatch.setattr(operations, "run_handler", handler)
    with ThreadPoolExecutor(max_workers=2) as pool:
        call = pool.submit(dispatch, root, "session", "call", {
            "instance": "team.study", "operation": "save", "inputs": {},
            "request_id": "save-progress", "expected_revision": 0,
        })
        assert running.wait(timeout=5), call.result()
        switched = pool.submit(switch)
        assert call.result()["revision"] == 1
        assert switched.result() == "state_migration_required"
    assert (root / "flowkit.yaml").read_bytes() == original

    # A compatible upgrade and rollback preserve the saved work. Another
    # instance of the same package can switch to 2.0.0 with its empty state.
    select_package(root, "team.study", "practice@1.1.0", "practice@1.0.0")
    select_package(root, "team.study", "practice@1.0.0", "practice@1.1.0")
    assert (root / "flowkit.yaml").read_bytes() == original
    select_package(root, "personal.study", "practice@2.0.0", "practice@1.0.0")
    assert dispatch(root, "session", "state", {"instance": "team.study"}) == {
        "ok": True, "revision": 1, "state": {"progress": "done"},
    }


def test_conflicting_local_instructions_block_release_switch(package):
    root, source, case = package
    manifest = case["extension"]
    install_package(root, source)
    manifest["version"] = "2.0.0"
    manifest["entry"] = "summarize"
    manifest["skills"]["summarize"] = manifest["skills"].pop("review")
    (source / "extension.yaml").write_text(dump_yaml(manifest))
    install_package(root, source)
    original = dump_yaml(case["shared"])
    (root / "flowkit.yaml").write_text(original)
    with pytest.raises(EngineError):
        select_package(root, "team.study", "practice@2.0.0", "practice@1.0.0")
    assert (root / "flowkit.yaml").read_text() == original
    assert load_project(root).instances["team.study"].package.ref == "practice@1.0.0"


@pytest.mark.parametrize("damage", ["added", "deleted", "binary", "hidden", "metadata", "symlink", "hardlink"])
def test_verify_every_installed_payload_before_use(package, damage):
    root, source, _ = package
    ref = install_package(root, source)["ref"]
    installed = load_package(root, ref).root
    if damage == "added":
        (installed / "new.py").write_text("pass")
    elif damage == "deleted":
        (installed / "file.bin").unlink()
    elif damage == "binary":
        (installed / "file.bin").write_bytes(b"\0\x00")
    elif damage == "hidden":
        (installed / ".env").write_text("extra")
    elif damage == "metadata":
        (installed.parent / "metadata.yaml").write_text("ref: practice@0.0.1\n")
    elif damage == "symlink":
        (installed / "file.bin").unlink()
        (installed / "file.bin").symlink_to(source / "file.bin")
    else:
        os.link(installed / "file.bin", root / "link")
    for action in (lambda: load_package(root, ref), lambda: list_packages(root),
                   lambda: install_package(root, source)):
        with pytest.raises(EngineError) as error:
            action()
        assert error.value.code in {"package_integrity", "invalid_path"}


@pytest.mark.parametrize("entry", ["symbolic-file", "symbolic-dir", "fifo", "missing", "unknown"])
def test_invalid_sources_do_not_publish_partial_snapshots(package, entry):
    root, source, case = package
    if entry == "symbolic-file":
        (source / "escape").symlink_to(source / "file.bin")
    elif entry == "symbolic-dir":
        (source / "escape").symlink_to(source / "instructions", target_is_directory=True)
    elif entry == "fifo":
        os.mkfifo(source / "pipe")
    else:
        if entry == "missing":
            case["extension"]["skills"]["review"]["instructions"] = {"file": "absent.md"}
        else:
            case["extension"]["unexpected"] = True
        (source / "extension.yaml").write_text(dump_yaml(case["extension"]))
    with pytest.raises(EngineError):
        install_package(root, source)
    assert list_packages(root) == []
    assert not list(root.rglob(".install-*"))


def test_registry_cannot_write_through_link(package, tmp_path):
    root, source, _ = package
    destination = tmp_path / "external"
    destination.mkdir()
    (root / ".flowkit/engine").mkdir(parents=True)
    (root / ".flowkit/engine/packages").symlink_to(destination, target_is_directory=True)
    with pytest.raises(EngineError) as error:
        install_package(root, source)
    assert error.value.code == "invalid_path"
    assert list(destination.iterdir()) == []


@pytest.mark.parametrize("ref", ["bad/route@1.0.0", "a@1.0", "a@01.2.3", "a@1.0.1-rc.1", "a@1.*", None])
def test_release_reference_does_not_fall_back(tmp_path, ref):
    with pytest.raises(EngineError) as error:
        load_package(tmp_path, ref)
    assert error.value.code == "invalid_reference"


def test_racing_installs_preserve_one_snapshot_and_release_lock(package, tmp_path):
    root, source, _ = package
    other = shutil.copytree(source, tmp_path / "other")
    (other / "file.bin").write_bytes(b"other")
    candidates = [source, other] * 4

    def install(path):
        try:
            return install_package(root, path)["status"]
        except EngineError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(install, candidates))
    assert sorted(results) == ["installed"] + ["package_conflict"] * 4 + ["unchanged"] * 3
    assert list_packages(root)[0]["digest"] == validate_package(candidates[results.index("installed")]).digest
    assert not list(root.rglob(".install-*"))
