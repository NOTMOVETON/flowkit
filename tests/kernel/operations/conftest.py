"""A project with two instances of an extension that has one operation."""

from __future__ import annotations

import pytest
from kernel_operations import FILES, MANIFEST


@pytest.fixture
def lab(project, make_extension):
    project.ok("install", source=str(make_extension(files=FILES, **MANIFEST)))
    project.ok("connect", extension="sample", folder="first")
    project.ok("connect", extension="sample", folder="second")
    return project


@pytest.fixture
def progress(lab):
    """Return the stored progress of an instance; an absent file is an empty part."""
    def read(instance: str = "first") -> dict:
        path = f"{instance}/state/progress.yaml"
        return lab.yaml(path) if (lab.root / path).exists() else {}
    return read
