"""A project with notes, driven through the wrappers. No test touches the real user home or a real host."""

from __future__ import annotations

from pathlib import Path

import pytest

from adapter_support import FakeKernel, Space
from flowkit.adapters.common.agent import Services
from flowkit.adapters.common.bindings import Bindings


@pytest.fixture(autouse=True)
def flowkit_home(tmp_path, monkeypatch) -> Path:
    home = tmp_path / "flowkit-home"
    monkeypatch.setenv("FLOWKIT_HOME", str(home))
    monkeypatch.setenv("HOME", str(tmp_path / "user-home"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)  # Units of services go there.
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for name in ("FLOWKIT_SESSION", "FLOWKIT_BIN", "FLOWKIT_PLUGIN_VERSION", "CLAUDE_CODE_SESSION_ID",
                 "CLAUDE_PROJECT_DIR", "CODEX_THREAD_ID"):
        monkeypatch.delenv(name, raising=False)
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    monkeypatch.chdir(outside)
    return home


@pytest.fixture
def space(tmp_path) -> Space:
    """An approved project with one Core instance named ``notes``."""
    project = Space(tmp_path / "project")
    project.ok("init", description="A test project")
    project.ok("connect", extension="core", folder="notes")
    return project


@pytest.fixture
def services(flowkit_home) -> Services:
    """The real kernel; waiting takes no time."""
    real = Services.of_user()
    return Services(real.dispatch, real.bindings, pause=lambda seconds: None)


@pytest.fixture
def fake(flowkit_home):
    """Build services over a kernel with prepared answers."""
    def make(**answers) -> tuple[FakeKernel, Services]:
        kernel = FakeKernel(answers)
        return kernel, Services(kernel, Bindings(flowkit_home / "sessions"), pause=kernel.pauses.append)
    return make
