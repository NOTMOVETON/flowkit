"""Projects whose notes have change rules."""

from __future__ import annotations

import pytest
from kernel_hooks import FILES, MANIFEST


@pytest.fixture
def lab(project, make_extension):
    """Instances ``a`` and ``b`` of an extension with change rules."""
    project.ok("install", source=str(make_extension(files=FILES, **MANIFEST)))
    for folder in ("a", "b"):
        project.ok("connect", extension="sample", folder=folder)
    return project


@pytest.fixture
def note(lab):
    """Write a file, register it and return the whole result."""
    def add(path: str, text: str = "one\n", *, instance: str = "a", rule=None, **fields) -> dict:
        lab.write(f"{instance}/{path}", text)
        result = lab.ok("register", instance=instance, paths=[path], **fields)
        if rule is not None:
            lab.ok("describe", instance=instance, note=path, on_change=rule)
        return result
    return add
