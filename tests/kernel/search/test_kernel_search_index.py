import os
from pathlib import Path
import shutil
import sqlite3

import pytest

from flowkit.kernel.io.files import project_lock


def status(workspace):
    return workspace.ok("index", human=False)


def indexed(workspace):
    """Read titles directly, because a search would repair the index first."""
    with sqlite3.connect(workspace.root / ".flowkit/index/index.sqlite3") as db:
        return {name: context for name, context in db.execute(
            "SELECT name, chunks.text FROM documents LEFT JOIN chunks ON document = documents.id")}


def test_registration_updates_the_index_at_once(one, note):
    note(one, "a", "n.md", "motor")
    assert indexed(one) == {"n": "motor"}
    note(one, "a", "n.md", "engine")
    assert indexed(one) == {"n": "engine"}
    (one.root / "a/n.md").rename(one.root / "a/moved.md")
    one.ok("check", instance="a")
    assert status(one)["outdated"] == 0
    one.ok("describe", instance="a", note="n", id="renamed", type="report", about="Subject")
    assert indexed(one) == {"renamed": "engine"} and status(one)["outdated"] == 0
    one.ok("forget", instance="a", note="renamed")
    assert indexed(one) == {}


def test_an_unregistered_edit_is_not_indexed(one, note, find):
    note(one, "a", "n.md", "motor")
    one.write("a/n.md", "engine")
    one.ok("check", instance="a")
    one.ok("index", action="rebuild")
    assert find(one, "motor") == ["n"] and find(one, "engine") == []
    (one.root / "a/n.md").unlink()
    assert find(one, "motor") == ["n"]


def test_without_a_registered_copy_the_edit_is_shown_until_it_is_registered(one, note, find):
    note(one, "a", "n.md", "motor")
    one.write("a/n.md", "engine")
    shutil.rmtree(one.root / ".flowkit")
    assert find(one, "engine") == ["n"]
    assert status(one)["outdated"] == 1
    one.write("a/n.md", "wheel")
    assert find(one, "wheel") == ["n"] and find(one, "engine") == []
    one.ok("accept", instance="a", notes=["n"])
    assert status(one)["outdated"] == 0
    (one.root / "a/n.md").unlink()
    shutil.rmtree(one.root / ".flowkit")
    assert find(one, "wheel") == []


def test_a_fresh_clone_and_a_changed_map_are_caught_up(one, note, find):
    note(one, "a", "n.md", "motor")
    note(one, "a", "gone.md", "motor")
    shutil.rmtree(one.root / ".flowkit")
    assert set(find(one, "motor")) == {"n", "gone"}
    one.ok("check", instance="a")  # A session that never looked would be asked about its own edit.
    # What git pull does: files and maps change without a command.
    before = {name: one.read(f"a/{name}") for name in ("map.yaml", "n.md")}
    note(one, "a", "n.md", "engine")
    note(one, "a", "new.md", "engine")
    one.ok("forget", instance="a", note="gone")
    after = one.read("a/map.yaml")
    for name, text in before.items():
        one.write(f"a/{name}", text)
    assert set(find(one, "motor")) == {"n", "gone"} and find(one, "engine") == []
    one.write("a/map.yaml", after)
    one.write("a/n.md", "engine")
    assert status(one)["outdated"] == 3
    assert set(find(one, "engine")) == {"n", "new"} and find(one, "motor") == []


def test_a_disconnected_instance_leaves_the_index(nested, note):
    note(nested, "b", "n.md", "motor")
    nested.ok("disconnect", address="b")
    assert nested.ok("index", action="sync")["removed"] == 1
    assert status(nested)["documents"] == 0


def test_a_failing_index_does_not_disturb_registration(one, note, find, index_folder):
    note(one, "a", "n.md", "motor")
    shutil.rmtree(index_folder)
    index_folder.write_text("not a folder")
    note(one, "a", "m.md", "motor")
    index_folder.unlink()
    assert set(find(one, "motor")) == {"n", "m"}


def test_registration_does_not_wait_for_a_busy_index(one, note, find, index_folder):
    note(one, "a", "n.md", "motor")
    db = sqlite3.connect(index_folder / "index.sqlite3", isolation_level=None)
    db.execute("BEGIN IMMEDIATE")
    note(one, "a", "m.md", "motor")
    db.execute("ROLLBACK")
    db.close()
    assert set(find(one, "motor")) == {"n", "m"}


@pytest.mark.parametrize("damage", [b"", b"no database" * 1000])
def test_a_damaged_index_is_built_again(one, note, find, index_folder, damage):
    note(one, "a", "n.md", "motor")
    for suffix in ("", "-wal", "-shm"):
        (index_folder / f"index.sqlite3{suffix}").write_bytes(damage)
    assert find(one, "motor") == ["n"]


def test_the_index_is_not_written_through_a_link(one, note, index_folder, tmp_path):
    note(one, "a", "n.md", "motor")
    target = tmp_path / "foreign"
    (index_folder / "index.sqlite3").rename(target)
    (index_folder / "index.sqlite3").symlink_to(target)
    one.fails("search", "unsafe_store", instance="a", query="motor")


def test_search_can_open_while_sqlite_removes_shared_memory(one, note, find, index_folder, tmp_path, monkeypatch):
    note(one, "a", "n.md", "motor")
    # lstat can still see the inode after the last connection has unlinked its name.
    scratch = tmp_path / "vanishing"
    with scratch.open("wb") as file:
        scratch.unlink()
        unlinked = os.fstat(file.fileno())
    assert unlinked.st_nlink == 0
    shared = index_folder / "index.sqlite3-shm"
    original = Path.lstat

    def during_close(path):
        return unlinked if path == shared else original(path)

    monkeypatch.setattr(Path, "lstat", during_close)
    assert find(one, "motor") == ["n"]


@pytest.mark.parametrize("suffix", ["", "-shm", "-wal", "-journal"])
def test_search_still_refuses_hard_links(one, note, index_folder, tmp_path, suffix):
    note(one, "a", "n.md", "motor")
    path = index_folder / f"index.sqlite3{suffix}"
    path.touch(exist_ok=True)
    (tmp_path / "second-name").hardlink_to(path)
    error = one.fails("search", "unsafe_store", instance="a", query="motor")
    assert error["details"]["path"] == str(path)


def test_other_rules_of_splitting_start_a_new_index(one, note, parts):
    note(one, "a", "n.md", "# T\n## A\n" + "motor " * 80 + "\n## B\n" + "motor " * 80)
    assert status(one)["chunks"] == 2
    parts.chunker = type(parts.chunker)(max_tokens=50)
    assert status(one)["outdated"] == 1
    assert one.ok("index", action="sync")["chunks"] > 2


def test_files_without_text_are_counted_but_not_found(one):
    one.write("a/data.bin", "motor \0")
    one.write("a/huge.txt", "motor " * 800_000)
    (one.root / "a/latin.txt").write_bytes("motor é".encode("latin-1"))
    one.ok("register", instance="a", paths=["data.bin", "huge.txt", "latin.txt"])
    shown = status(one)
    assert (shown["documents"], shown["skipped"], shown["outdated"]) == (0, 3, 0)
    assert one.ok("search", instance="a", query="motor data huge")["results"] == []


def test_search_does_not_need_the_project_lock(one, note, find):
    note(one, "a", "n.md", "motor")
    with project_lock(one.root):
        assert find(one, "motor") == ["n"]


def test_index_commands(one, note):
    empty = status(one)
    assert (empty["documents"], empty["chunks"], empty["outdated"]) == (0, 0, 0)
    assert empty["methods"]["lexical"] == {"available": True}
    note(one, "a", "n.md", "motor")
    shutil.rmtree(one.root / ".flowkit")
    assert status(one)["outdated"] == 1
    synced = one.ok("index", human=False, action="sync")
    assert (synced["updated"], synced["removed"], synced["documents"]) == (1, 0, 1)
    assert one.ok("index", action="sync")["updated"] == 0
    assert one.ok("index", action="rebuild")["updated"] == 1
    one.fails("index", "schema_validation", action="drop")


def test_many_registered_notes_take_one_transaction(one, monkeypatch):
    from flowkit.kernel.search import catalogue
    statements = []
    real = catalogue._connect

    def connect(folder, busy_seconds):
        db = real(folder, busy_seconds)
        db.set_trace_callback(statements.append)
        return db
    monkeypatch.setattr(catalogue, "_connect", connect)
    names = [f"n{number}.md" for number in range(5)]
    for name in names:
        one.write(f"a/{name}", f"motor {name}\n")
    one.ok("register", instance="a", paths=names)
    assert statements.count("BEGIN IMMEDIATE") <= 2, "One to create the tables and one for all notes"
    statements.clear()
    assert len(one.ok("search", instance="a", query="motor")["results"]) == 5
    assert "BEGIN IMMEDIATE" not in statements, "Nothing was left for the search"
