"""Shared file primitives under real filesystem errors and unusual project input."""

import json
import os

import pytest

from flowkit.engine.files import (
    dump_yaml, ensure_dir, list_entries, load_yaml, project_lock, read_bytes, read_text, write_text,
)
from flowkit.engine.model import EngineError


@pytest.mark.parametrize("relative", ["", ".", "/tmp/x", "a//b", "..", "a/../b", "./file",
                                      "a/./file", "a\\b", "a/", "x\0file", "name\nbad"])
def test_normalized_owner_relative_paths_only(tmp_path, relative):
    with pytest.raises(EngineError) as failure:
        write_text(tmp_path, relative, "hello")
    assert failure.value.code == "invalid_path"
    assert not list(tmp_path.iterdir())


def test_regular_file_confinement_and_size_in_bytes(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    dest = tmp_path / "outside"
    dest.write_text("external")
    (root / "alias").symlink_to(tmp_path, target_is_directory=True)
    (root / "redirect").symlink_to(dest)
    (root / "hard").hardlink_to(dest)
    os.mkfifo(root / "pipe")
    for path in ["alias/outside", "redirect", "pipe", "alias"]:
        with pytest.raises(EngineError):
            read_bytes(root, path)
        with pytest.raises(EngineError):
            write_text(root, path, "replaced")
    with pytest.raises(EngineError):
        read_bytes(root, "hard", reject_hardlinks=True)
    assert dest.read_text() == "external"
    write_text(root, "a/b", "π")
    assert read_text(root, "a/b", max_bytes=2) == "π"
    with pytest.raises(EngineError) as failure:
        read_text(root, "a/b", max_bytes=1)
    assert failure.value.code == "file_too_large"
    (root / "a/c").write_bytes(b"\xff")
    with pytest.raises(EngineError) as failure:
        read_text(root, "a/c")
    assert failure.value.code == "invalid_utf8"


def test_exclusive_publication_and_failure_leave_the_last_revision_intact(tmp_path, monkeypatch):
    write_text(tmp_path, "releases/one.md", "old", exclusive=True)
    path = tmp_path / "releases/one.md"
    path.chmod(0o640)
    with pytest.raises(EngineError) as exc:
        write_text(tmp_path, "releases/one.md", "changed", exclusive=True)
    assert exc.value.code == "already_exists"

    def fail(*args, **kwargs):
        raise OSError("cannot commit")

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", fail)
        with pytest.raises(EngineError):
            write_text(tmp_path, "releases/one.md", "proposed")
        assert list_entries(tmp_path, "releases") == ["one.md"]
        assert path.read_text() == "old"
    write_text(tmp_path, "releases/one.md", "new")
    assert path.read_text() == "new" and path.stat().st_mode & 0o777 == 0o640


def test_project_lock_rejects_non_private_files(tmp_path):
    path = ensure_dir(tmp_path, ".flowkit/engine") / "project.lock"
    external = tmp_path / "external"
    external.touch()
    path.hardlink_to(external)
    with pytest.raises(EngineError):
        with project_lock(tmp_path):
            pytest.fail("A shared lock file was used")
    path.unlink()
    path.symlink_to(external)
    with pytest.raises(EngineError):
        with project_lock(tmp_path):
            pytest.fail("A symbolic lock file was used")


def test_yaml_preserves_json_unicode_and_scalar_meanings():
    data = {"🚀": ["yes", "on", "2026-03-16", "1e10", ".NaN", "0123", None, True, 10.3, "Καλημέρα"]}
    assert load_yaml(json.dumps(data)) == data
    assert load_yaml(dump_yaml(data)) == data
    assert load_yaml("on: no\nr: 12:45\n") == {"on": "no", "r": "12:45"}


@pytest.mark.parametrize("text", [
    "a: 1\na: 2", "a: &a [*a]", "a: .inf", "a: -.NaN", "a: 1e1000",
    "null: key", "[1,2]", "a: !unknown value", "x: {<<: {key: value}}",
    r'{"bad":"\ud800"}', r'{"\ud83d\ude80":"ok","🚀":"collision"}',
])
def test_bad_yaml_is_rejected(text):
    with pytest.raises(EngineError) as exc:
        load_yaml(text)
    assert exc.value.code == "invalid_yaml"
