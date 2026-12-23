"""Store, delivery and receipt invariants across retries and isolated callers."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import sqlite3
import subprocess
import sys

import pytest

from flowkit.engine.files import read_yaml
from flowkit.engine.model import EngineError
from flowkit.engine.services import SessionStore
from flowkit.engine.services.store import (
    check_request,
    deserialize,
    digest,
    replay,
    save_receipt,
    serialize,
    transaction,
    validate_session,
)

EXAMPLES = Path(__file__).resolve().parents[2] / "examples/engine"


def test_confirmation_follows_the_static_delivery_sequence(tmp_path):
    tokens = {}
    for case in read_yaml(EXAMPLES, "sessions-cases.yaml")["delivery"]:
        store = SessionStore(tmp_path)
        session = case["session"]
        if case["event"] == "prepare":
            before = store.received(session)
            tokens[case["token"]] = store.prepare(session, case["fragments"])
            assert store.received(session) == before
        elif case["event"] == "acknowledge":
            store.acknowledge(session, tokens[case["token"]])
        elif case["event"] == "reset":
            store.reset(session)
        if "expected_received" in case:
            assert store.received(session) == case["expected_received"]


def test_confirm_exact_fragments_for_this_project_and_session(tmp_path):
    second = tmp_path / "another project"
    second.mkdir()
    first_store = SessionStore(tmp_path)
    second_store = SessionStore(second)
    token = first_store.prepare("main", {"project": "one"})
    first_store.acknowledge("worker", token)
    second_store.acknowledge("main", token)
    assert first_store.received("worker") == {}
    assert second_store.received("main") == {}
    assert first_store.received("main") == {}
    first_store.acknowledge("main", token)
    assert first_store.received("main") == {"project": "one"}
    # A reset invalidates tokens still awaiting their first confirmation.
    outstanding = first_store.prepare("main", {"more": "two"})
    worker = first_store.prepare("worker", {"other": "three"})
    first_store.reset("main")
    first_store.acknowledge("main", outstanding)
    first_store.acknowledge("worker", worker)
    assert first_store.received("main") == {}
    assert first_store.received("worker") == {"other": "three"}


def test_late_delivery_adds_only_missing_or_older_fragments(tmp_path):
    store = SessionStore(tmp_path)
    earlier = store.prepare("s", {"a": "1", "b": "2"})
    later = store.prepare("s", {"b": "3", "c": "4"})
    store.acknowledge("s", later)
    store.acknowledge("s", earlier)
    store.acknowledge("s", earlier)
    assert store.received("s") == {"a": "1", "b": "3", "c": "4"}
    assert store.prepare("s", {}) == {}
    store.acknowledge("s", {})
    with pytest.raises(EngineError, match="token"):
        store.acknowledge("s", {"a": "forged"})
    assert store.received("s")["a"] == "1"


@pytest.mark.parametrize("session", ["", " ", "two keys", "line\nbreak", "\x00", None, 4, "x" * 257])
def test_invalid_sessions_do_not_initialize_a_store(tmp_path, session):
    with pytest.raises(EngineError) as caught:
        SessionStore(tmp_path).received(session)
    assert caught.value.code == "invalid_session"
    assert not (tmp_path / ".flowkit").exists()


def test_identifier_and_value_checks():
    validate_session("thread:/root/worker-1")
    check_request("request-42", 0)
    for bad in (False, 1.0, -1):
        with pytest.raises(EngineError):
            check_request("id", bad)
    with pytest.raises(EngineError):
        check_request("   ")
    assert digest({"x": 1, "z": [True]}) == digest({"z": [True], "x": 1})
    assert digest({"x": 1}) != digest({"x": True})
    for value in (float("nan"), set(), "\ud800"):
        with pytest.raises(EngineError):
            digest(value)


def test_commit_and_rollback_preserve_the_snapshot_and_its_receipt(tmp_path):
    saved = {"done": "Første", "null": "false"}
    effect = digest({"instance": "a", "inputs": saved})
    with transaction(tmp_path) as db:
        db.execute("INSERT INTO states VALUES (?, ?, ?, ?)", ("a", "example", 1, serialize(saved)))
        call_id = save_receipt(db, "operations", "id", effect, saved)
    with pytest.raises(RuntimeError):
        with transaction(tmp_path) as db:
            db.execute("UPDATE states SET revision=2, payload='{}'")
            save_receipt(db, "operations", "new", effect, {})
            raise RuntimeError("interrupted")
    with transaction(tmp_path, write=False) as db:
        revision, payload = db.execute("SELECT revision, payload FROM states").fetchone()
        assert revision == 1 and deserialize(payload) == saved
        assert replay(db, "operations", "id", effect) == (call_id, saved)
        assert replay(db, "operations", "new", effect) is None
        assert replay(db, "assignments:s", "id", effect) is None
        with pytest.raises(EngineError) as caught:
            replay(db, "operations", "id", digest({}))
        assert caught.value.code == "request_id_conflict"


@pytest.mark.parametrize("suffix", ["", "-journal", "-wal", "-shm"])
@pytest.mark.parametrize("link", ["symlink", "hardlink"])
def test_reject_unsafe_database_and_recovery_files(tmp_path, suffix, link):
    folder = tmp_path / ".flowkit/engine"
    folder.mkdir(parents=True)
    target = tmp_path / "untouched"
    target.write_bytes(b"existing data")
    path = folder / ("store.sqlite3" + suffix)
    if link == "symlink":
        path.symlink_to(target)
    else:
        path.hardlink_to(target)
    with pytest.raises(EngineError) as caught:
        SessionStore(tmp_path).received("main")
    assert caught.value.code == "unsafe_storage"
    assert target.read_bytes() == b"existing data"


@pytest.mark.parametrize("part", [".flowkit", ".flowkit/engine"])
def test_reject_link_in_store_directory(tmp_path, part):
    outside = tmp_path / "outside"
    outside.mkdir()
    path = tmp_path / part
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(outside, target_is_directory=True)
    with pytest.raises(EngineError):
        SessionStore(tmp_path).received("main")
    assert list(outside.iterdir()) == []


def test_wrong_database_is_preserved_and_errors_are_typed(tmp_path):
    folder = tmp_path / ".flowkit/engine"
    folder.mkdir(parents=True)
    database = folder / "store.sqlite3"
    db = sqlite3.connect(database)
    try:
        db.execute("CREATE TABLE unrelated(a INTEGER)")
        db.commit()
    finally:
        db.close()
    with pytest.raises(EngineError) as caught:
        SessionStore(tmp_path).received("main")
    assert caught.value.code == "incompatible_store"
    db = sqlite3.connect(database)
    try:
        assert db.execute("SELECT name FROM sqlite_schema").fetchall() == [("unrelated",)]
    finally:
        db.close()


def test_simultaneous_first_open_and_confirmation(tmp_path):
    def send(i):
        store = SessionStore(tmp_path)
        token = store.prepare("main", {f"fragment:{i}": f"value:{i}"})
        store.acknowledge("main", token)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(send, range(16)))
    assert SessionStore(tmp_path).received("main") == {
        f"fragment:{i}": f"value:{i}" for i in range(16)
    }
    assert os.stat(tmp_path / ".flowkit/engine/store.sqlite3").st_mode & 0o077 == 0


def test_process_death_cannot_commit_a_partial_snapshot_or_receipt(tmp_path):
    with transaction(tmp_path) as db:
        db.execute("INSERT INTO states VALUES ('a', 'example', 1, '{}')")
    script = """
import os
import sys
from pathlib import Path
from flowkit.engine.services.store import transaction, save_receipt
with transaction(Path(sys.argv[1])) as db:
    db.execute("UPDATE states SET revision=2")
    save_receipt(db, 'operations', 'lost', 'effect', {'done': 'new'})
    os._exit(17)
"""
    child = subprocess.run([sys.executable, "-c", script, str(tmp_path)], timeout=15)
    assert child.returncode == 17
    with transaction(tmp_path, write=False) as db:
        assert db.execute("SELECT revision FROM states").fetchone()[0] == 1
        assert replay(db, "operations", "lost", "effect") is None
