from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path

import pytest

from flowkit.codex import registry


@pytest.fixture
def profile(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    return tmp_path / "config" / "flowkit" / "codex"


def project(path: Path) -> Path:
    path.mkdir(parents=True)
    (path / "flowkit.yaml").write_text("format: 1\n", encoding="utf-8")
    return path


def test_read_only_probe_and_unbind_without_registry(tmp_path, profile):
    root = project(tmp_path / "project")
    assert registry.resolve(root) is None
    assert registry.resolve(tmp_path) is None
    assert registry.lookup("main") is None
    assert registry.status() == {"ok": True, "projects": []}
    registry.bind("main", None)
    registry.deactivate(root)
    with pytest.raises(ValueError, match="not active"):
        registry.bind("main", root)
    assert not profile.exists()


def test_canonical_activation_and_nearest_project(tmp_path, profile):
    root = project(tmp_path / "project")
    docs = root / "docs"
    docs.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(root, target_is_directory=True)
    assert registry.activate(alias) == {"ok": True, "project": str(root)}
    assert registry.status()["projects"] == [str(root)]
    assert registry.resolve(alias / "docs") == root
    assert registry.resolve(docs / "..") == root
    nested = project(root / "private")
    assert registry.resolve(nested) is None
    registry.activate(nested)
    assert registry.resolve(nested) == nested
    registry.deactivate(nested)
    assert registry.resolve(nested) is None
    outside = tmp_path / "outside"
    outside.mkdir()
    (docs / "outside").symlink_to(outside, target_is_directory=True)
    assert registry.resolve(docs / "outside") is None
    assert registry.resolve(outside) is None
    assert sorted(p.name for p in root.iterdir()) == ["docs", "flowkit.yaml", "private"]


def test_bindings_revoked_and_not_restored_after_reactivation(tmp_path, profile):
    first = project(tmp_path / "first")
    second = project(tmp_path / "second")
    registry.activate(first)
    registry.activate(second)
    registry.bind("main", first)
    registry.bind("worker", second)
    registry.bind("sibling", first)
    assert registry.lookup("main") == first
    assert registry.lookup("worker") == second
    assert registry.lookup("missing") is None
    registry.activate(first)
    assert registry.lookup("main") == first
    registry.bind("main", None)
    assert registry.lookup("main") is None
    assert registry.lookup("sibling") == first
    registry.deactivate(first)
    registry.activate(first)
    assert registry.lookup("sibling") is None
    assert registry.lookup("worker") == second


def test_directory_replacement_cannot_reuse_approval(tmp_path, profile):
    root = project(tmp_path / "project")
    registry.activate(root)
    registry.bind("main", root)
    moved = root.rename(tmp_path / "moved")
    project(root)
    assert registry.resolve(root) is None
    assert registry.resolve(moved) is None
    assert registry.lookup("main") is None
    assert registry.status()["projects"] == []
    registry.activate(root)
    assert registry.lookup("main") is None
    assert registry.resolve(root) == root


def test_regular_marker_and_missing_root(tmp_path, profile):
    root = project(tmp_path / "project")
    nested = root / "private"
    nested.mkdir()
    (nested / "flowkit.yaml").symlink_to(root / "flowkit.yaml")
    registry.activate(root)
    assert registry.resolve(nested) is None
    with pytest.raises(ValueError, match="regular flowkit.yaml"):
        registry.activate(nested)
    registry.bind("main", root)
    # Engine updates may atomically replace the manifest.
    replacement = root / "new.yaml"
    replacement.write_text("format: 1\n", encoding="utf-8")
    replacement.replace(root / "flowkit.yaml")
    assert registry.lookup("main") == root
    (root / "flowkit.yaml").unlink()
    assert registry.lookup("main") is None
    root.rename(tmp_path / "moved")
    registry.deactivate(root)
    assert registry.status()["projects"] == []


def test_default_location(tmp_path, profile, monkeypatch):
    monkeypatch.delenv("XDG_CONFIG_HOME")
    registry.activate(project(tmp_path / "project"))
    assert (tmp_path / "home" / ".config" / "flowkit" / "codex" / "registry.sqlite3").is_file()
    assert not profile.exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits")
def test_registry_permissions_and_symlinks(tmp_path, profile):
    root = project(tmp_path / "project")
    registry.activate(root)
    database = profile / "registry.sqlite3"
    assert profile.stat().st_mode & 0o777 == 0o700
    assert database.stat().st_mode & 0o777 == 0o600
    database.chmod(0o644)
    with pytest.raises(ValueError, match="owner-private"):
        registry.status()
    database.chmod(0o600)
    actual = database.rename(profile / "other.sqlite3")
    database.symlink_to(actual)
    with pytest.raises(ValueError, match="Invalid registry path"):
        registry.activate(root)
    assert database.is_symlink()


def test_concurrent_activation_and_bindings(tmp_path, profile):
    roots = [project(tmp_path / str(i)) for i in range(12)]

    def activate_and_bind(index):
        root = roots[index]
        registry.activate(root)
        registry.bind(str(index), root)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(activate_and_bind, range(len(roots))))
    assert set(registry.status()["projects"]) == {str(root) for root in roots}
    assert [registry.lookup(str(i)) for i in range(len(roots))] == roots


@pytest.mark.parametrize("thread", ["", " ", "null\0id", "two words", "a" * 257, None])
def test_invalid_thread(thread, profile):
    with pytest.raises(ValueError, match="thread identity"):
        registry.lookup(thread)
    with pytest.raises(ValueError, match="thread identity"):
        registry.bind(thread, None)
    assert not profile.exists()


def test_concurrent_explicit_binding_cannot_switch_project(tmp_path, profile):
    roots = [project(tmp_path / name) for name in ("one", "two")]
    for root in roots:
        registry.activate(root)

    def bind(root):
        try:
            registry.bind("shared-thread", root, replace=False)
        except ValueError:
            return None
        return root

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(bind, roots))
    winners = [root for root in results if root is not None]
    assert len(winners) == 1
    assert registry.lookup("shared-thread") == winners[0]


def test_registry_parent_symlink_rejected(tmp_path, profile):
    target = tmp_path / "other-config"
    target.mkdir()
    profile.parent.parent.mkdir()
    profile.parent.symlink_to(target, target_is_directory=True)
    root = project(tmp_path / "project")
    with pytest.raises(ValueError, match="Invalid registry path"):
        registry.activate(root)
    assert not list(target.iterdir())


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits")
def test_existing_registry_parent_permissions_preserved(tmp_path, profile):
    profile.parent.mkdir(parents=True)
    profile.parent.chmod(0o755)
    registry.activate(project(tmp_path / "project"))
    assert profile.parent.stat().st_mode & 0o777 == 0o755


def test_project_cannot_supply_its_own_activation_registry(tmp_path, profile, monkeypatch):
    root = project(tmp_path / "workspace")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(root / "config"))
    with pytest.raises(ValueError, match="outside"):
        registry.activate(root)
    assert not (root / "config").exists()


def test_linked_project_and_registry_files_are_rejected(tmp_path, profile):
    root = project(tmp_path / "workspace")
    linked_manifest = tmp_path / "shared.yaml"
    linked_manifest.hardlink_to(root / "flowkit.yaml")
    with pytest.raises(ValueError, match="regular flowkit.yaml"):
        registry.activate(root)
    linked_manifest.unlink()
    registry.activate(root)
    (tmp_path / "shared.sqlite3").hardlink_to(profile / "registry.sqlite3")
    with pytest.raises(ValueError, match="Invalid registry path"):
        registry.status()


@pytest.mark.parametrize("suffix", ["-shm", "-wal", "-journal"])
def test_registry_rejects_linked_sqlite_sidecars(tmp_path, profile, suffix):
    registry.activate(project(tmp_path / "project"))
    outside = tmp_path / "outside"
    outside.write_bytes(b"untouched")
    (profile / ("registry.sqlite3" + suffix)).symlink_to(outside)
    with pytest.raises(ValueError, match="Invalid registry path"):
        registry.status()
    assert outside.read_bytes() == b"untouched"
