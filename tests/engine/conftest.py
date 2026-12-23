"""Shared realistic project fixtures. Keep host settings and trust grants isolated."""

from pathlib import Path
import shutil

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT / "examples/engine/workspace"
CORE = ROOT / "flowkit/engine/bundled/core-1.0.0"


@pytest.fixture(autouse=True)
def isolated_user_config(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "test config"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex home"))


@pytest.fixture
def example_root(tmp_path):
    from flowkit.engine.packages import install_package

    root = tmp_path / "workspace"
    shutil.copytree(WORKSPACE, root)
    for source in (CORE, root / "packages/demo", root / "packages/study"):
        install_package(root, source)
    return root


@pytest.fixture
def example_project(example_root):
    from flowkit.engine.packages import load_project

    return load_project(example_root)
