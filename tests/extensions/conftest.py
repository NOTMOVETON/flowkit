"""A project for the extensions that come with FlowKit. No test touches the real user home."""

from __future__ import annotations

from pathlib import Path

import pytest

from extension_support import EXAMPLES, Place


@pytest.fixture(autouse=True)
def flowkit_home(tmp_path, monkeypatch) -> Path:
    home = tmp_path / "flowkit-home"
    monkeypatch.setenv("FLOWKIT_HOME", str(home))
    monkeypatch.setenv("HOME", str(tmp_path / "user-home"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)  # Units of services go there.
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.delenv("FLOWKIT_SESSION", raising=False)
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    monkeypatch.chdir(outside)
    return home


@pytest.fixture
def place(tmp_path) -> Place:
    """An approved project with one Core instance named ``notes``."""
    project = Place(tmp_path / "project")
    project.ok("init", description="A test project")
    project.ok("connect", extension="core", folder="notes")
    return project


@pytest.fixture
def reading(place) -> Place:
    """The example connected as ``reading`` from its own folder, its operation approved."""
    folder = str(EXAMPLES / "reading-list")
    place.ok("approve", path=folder)
    place.ok("connect", extension=folder, folder="reading")
    return place


@pytest.fixture
def authoring(place) -> Place:
    """The extension for authors, installed the way a person does it."""
    place.ok("install", source="bundled:authoring")
    place.ok("connect", extension="authoring", folder="authoring")
    return place
