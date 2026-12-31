"""The project database: areas, transactions, safety of its files and parallel use."""

from concurrent.futures import ThreadPoolExecutor
import os
import sqlite3
import subprocess
import sys

import pytest

from flowkit.kernel.errors import KernelError
from flowkit.kernel.sessions.store import Area, Store, session_key

ONE = Area("one", (("CREATE TABLE one (value TEXT)",),))
TWO = Area("two", (("CREATE TABLE two (value TEXT)",),))


def values(root, area=ONE):
    with Store(root).transaction(area, write=False) as db:
        return [row[0] for row in db.execute(f"SELECT value FROM {area.name} ORDER BY value")]


def test_areas_add_their_tables_independently(tmp_path):
    with Store(tmp_path).transaction(ONE) as db:
        db.execute("INSERT INTO one VALUES ('kept')")
    with Store(tmp_path).transaction(ONE, TWO) as db:
        db.execute("INSERT INTO two SELECT value FROM one")
    assert values(tmp_path, TWO) == ["kept"]
    db = sqlite3.connect(tmp_path / ".flowkit/store.sqlite3")
    assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    db.close()


def test_a_migration_runs_once_and_keeps_data(tmp_path):
    with Store(tmp_path).transaction(ONE) as db:
        db.execute("INSERT INTO one VALUES ('old')")
    newer = Area("one", (*ONE.migrations, ("ALTER TABLE one ADD COLUMN note TEXT DEFAULT 'x'",)))
    for _ in range(2):
        with Store(tmp_path).transaction(newer, write=False) as db:
            assert tuple(db.execute("SELECT value, note FROM one").fetchone()) == ("old", "x")
    with pytest.raises(KernelError) as caught:
        values(tmp_path)
    assert caught.value.code == "incompatible_store"


def test_a_failed_block_leaves_nothing(tmp_path):
    with pytest.raises(RuntimeError):
        with Store(tmp_path).transaction(ONE) as db:
            db.execute("INSERT INTO one VALUES ('lost')")
            raise RuntimeError("interrupted")
    assert values(tmp_path) == []
    with pytest.raises(KernelError) as caught:
        with Store(tmp_path).transaction(ONE, write=False) as db:
            db.execute("INSERT INTO one VALUES ('forbidden')")
    assert caught.value.code == "store_error"


def test_process_death_cannot_commit_a_part(tmp_path):
    script = """
import os, sys
from pathlib import Path
from flowkit.kernel.sessions.store import Area, Store
with Store(Path(sys.argv[1])).transaction(Area("one", (("CREATE TABLE one (value TEXT)",),))) as db:
    db.execute("INSERT INTO one VALUES ('lost')")
    os._exit(17)
"""
    child = subprocess.run([sys.executable, "-c", script, str(tmp_path)], timeout=30)
    assert child.returncode == 17
    assert values(tmp_path) == []


def test_first_use_by_many_threads(tmp_path):
    def add(index):
        with Store(tmp_path).transaction(ONE) as db:
            db.execute("INSERT INTO one VALUES (?)", (f"{index:02}",))

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(add, range(24)))
    assert values(tmp_path) == [f"{index:02}" for index in range(24)]
    assert os.stat(tmp_path / ".flowkit/store.sqlite3").st_mode & 0o077 == 0


def test_first_use_by_many_processes(tmp_path):
    script = """
import sys
from pathlib import Path
from flowkit.kernel.sessions.store import Area, Store
for index in range(5):
    with Store(Path(sys.argv[1])).transaction(Area("one", (("CREATE TABLE one (value TEXT)",),))) as db:
        db.execute("INSERT INTO one VALUES (?)", (sys.argv[2] + str(index),))
"""
    children = [subprocess.Popen([sys.executable, "-c", script, str(tmp_path), name]) for name in "abcdef"]
    assert [child.wait(timeout=60) for child in children] == [0] * 6
    assert len(values(tmp_path)) == 30


def test_a_busy_database_is_reported(tmp_path, monkeypatch):
    monkeypatch.setattr("flowkit.kernel.sessions.store._BUSY_SECONDS", 0.05)
    with Store(tmp_path).transaction(ONE):
        with pytest.raises(KernelError) as caught:
            with Store(tmp_path).transaction(ONE):
                pass
    assert caught.value.code == "store_busy"


@pytest.mark.parametrize("suffix", ["", "-journal", "-wal", "-shm"])
@pytest.mark.parametrize("link", ["symlink", "hardlink"])
def test_linked_files_are_refused(tmp_path, suffix, link):
    (tmp_path / ".flowkit").mkdir()
    target = tmp_path / "untouched"
    target.write_bytes(b"existing data")
    path = tmp_path / ".flowkit" / ("store.sqlite3" + suffix)
    path.symlink_to(target) if link == "symlink" else path.hardlink_to(target)
    with pytest.raises(KernelError) as caught:
        values(tmp_path)
    assert caught.value.code == "unsafe_store"
    assert target.read_bytes() == b"existing data"


def test_a_linked_folder_is_refused(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (tmp_path / ".flowkit").symlink_to(outside, target_is_directory=True)
    with pytest.raises(KernelError):
        values(tmp_path)
    assert list(outside.iterdir()) == []


def test_a_foreign_database_is_left_alone(tmp_path):
    (tmp_path / ".flowkit").mkdir()
    path = tmp_path / ".flowkit/store.sqlite3"
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE unrelated(a INTEGER)")
    db.commit()
    db.close()
    before = path.read_bytes()
    with pytest.raises(KernelError) as caught:
        values(tmp_path)
    assert caught.value.code == "incompatible_store"
    assert path.read_bytes() == before


def test_damaged_files_are_reported(tmp_path):
    (tmp_path / ".flowkit").mkdir()
    (tmp_path / ".flowkit/store.sqlite3").write_bytes(b"not a database at all" * 100)
    with pytest.raises(KernelError) as caught:
        values(tmp_path)
    assert caught.value.code == "store_error"


@pytest.mark.parametrize("key", ["", " ", "two keys", "line\nbreak", "\x00", None, 4, "x" * 257])
def test_invalid_session_keys(key):
    with pytest.raises(KernelError) as caught:
        session_key(key)
    assert caught.value.code == "invalid_session"


def test_valid_session_keys():
    assert session_key("thread:/root/worker-1") == "thread:/root/worker-1"
    assert session_key("ф" * 256)
