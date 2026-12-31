"""Projects with connected instances for the storage tests."""

from __future__ import annotations

import pytest


@pytest.fixture
def one(sample):
    """A project with the sample instance ``a``."""
    sample.ok("connect", extension="sample", folder="a")
    return sample


@pytest.fixture
def two(one, make_extension):
    """Instances ``a`` of the sample extension and ``b`` of another one."""
    source = make_extension("second-src", id="second", types={"claim": {"description": "A claim"}},
                            relations={"contradicts": {"description": "Against", "to": ["claim"]}})
    one.ok("install", source=str(source))
    one.ok("connect", extension="second", folder="b")
    return one


@pytest.fixture
def note(request):
    """Write a file and register it; return its entry as reported."""
    def add(workspace, instance: str, path: str, text: str = "", **fields) -> dict:
        folder = {item["address"]: item["path"] for item in workspace.status()["instances"]}[instance]
        workspace.write(path if folder == "." else f"{folder}/{path}", text or f"Text of {path}\n")
        return workspace.ok("register", instance=instance, paths=[path], **fields)["notes"][0]
    return add
