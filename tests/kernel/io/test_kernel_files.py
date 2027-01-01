import os
from pathlib import Path
import threading

import pytest

from flowkit.kernel.errors import KernelError
from flowkit.kernel.io import files, paths


def code(call, *args, **kwargs):
    with pytest.raises(KernelError) as caught:
        call(*args, **kwargs)
    return caught.value.code


def test_write_creates_folders_and_replaces_atomically(tmp_path):
    files.write_text(tmp_path, "a/b.txt", "one")
    (tmp_path / "a/b.txt").chmod(0o644)
    files.write_text(tmp_path, "a/b.txt", "two")
    assert files.read_text(tmp_path, "a/b.txt") == "two"
    assert (tmp_path / "a/b.txt").stat().st_mode & 0o777 == 0o644
    assert os.listdir(tmp_path / "a") == ["b.txt"]
    assert code(files.write_text, tmp_path, "a/b.txt", "three", exclusive=True) == "already_exists"


@pytest.mark.parametrize("path", ["../x", "/etc/passwd", "a//b", "./a", "a\\b", "", ".", "a\nb"])
def test_paths_stay_inside_their_owner(tmp_path, path):
    assert code(files.read_text, tmp_path, path) == "invalid_path"
    assert code(files.write_text, tmp_path, path, "x") == "invalid_path"


def test_symbolic_links_are_not_followed(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret").write_text("s")
    root = tmp_path / "root"
    root.mkdir()
    (root / "folder").symlink_to(outside)
    (root / "file").symlink_to(outside / "secret")
    assert code(files.read_text, root, "folder/secret") == "invalid_path"
    assert code(files.read_text, root, "file") == "invalid_path"
    assert code(files.write_text, root, "folder/new", "x") == "invalid_path"
    assert code(files.ensure_dir, root, "folder/sub") == "invalid_path"
    assert code(files.checked_path, root / "folder", directory=True) == "invalid_path"
    assert sorted(os.listdir(outside)) == ["secret"]


def test_missing_and_oversized_files(tmp_path):
    assert code(files.read_text, tmp_path, "none") == "missing_file"
    assert files.list_entries(tmp_path, "none") == []
    (tmp_path / "big").write_bytes(b"12345")
    assert code(files.read_bytes, tmp_path, "big", max_bytes=4) == "file_too_large"
    (tmp_path / "raw").write_bytes(b"\xff")
    assert code(files.read_text, tmp_path, "raw") == "invalid_utf8"


def test_project_lock_excludes_another_holder(tmp_path):
    order = []
    started = threading.Event()

    def other():
        started.set()
        with files.project_lock(tmp_path):
            order.append("other")

    with files.project_lock(tmp_path):
        thread = threading.Thread(target=other)
        thread.start()
        started.wait()
        thread.join(0.1)
        order.append("first")
    thread.join()
    assert order == ["first", "other"]
    assert (tmp_path / ".flowkit/lock").is_file()


def test_user_paths_follow_flowkit_home_then_xdg():
    home = paths.UserPaths.from_environment({"FLOWKIT_HOME": "/f", "XDG_DATA_HOME": "/d"})
    assert (home.config_file, home.extensions, home.models) == (
        Path("/f/config/config.yaml"), Path("/f/data/extensions"), Path("/f/cache/models"))
    xdg = paths.UserPaths.from_environment({"XDG_CONFIG_HOME": "/c", "XDG_DATA_HOME": "/d", "XDG_CACHE_HOME": "/h"})
    assert (xdg.approvals, xdg.data, xdg.cache) == (
        Path("/c/flowkit/approvals"), Path("/d/flowkit"), Path("/h/flowkit"))
    assert code(paths.UserPaths.from_environment, {"FLOWKIT_HOME": "relative"}) == "invalid_path"


def test_contains_and_join():
    assert paths.contains(".", "a") and paths.contains("a", "a/b") and paths.contains("a", "a")
    assert not paths.contains("a", "ab") and not paths.contains("a/b", "a")
    assert (paths.join(".", "x"), paths.join("a", "x"), paths.join("a", ".")) == ("x", "a/x", "a")


def test_publish_directory_reserves_a_new_name_and_cleans_up_on_failure(tmp_path):
    stage, root = tmp_path / "stage", tmp_path / "root"
    root.mkdir()
    assert code(files.publish_directory, root, "a/b", stage) == "missing_file"
    assert not (root / "a/b").exists()
    stage.mkdir()
    (stage / "item").write_text("first")
    (root / "link").symlink_to(stage)
    assert code(files.publish_directory, root, "link/new", stage) == "invalid_path"
    files.publish_directory(root, "a/b", stage)
    stage.mkdir()
    assert code(files.publish_directory, root, "a/b", stage) == "already_exists"
    assert (root / "a/b/item").read_text() == "first"
