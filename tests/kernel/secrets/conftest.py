"""A project with two instances of an extension that needs secrets, and none of them set."""

from __future__ import annotations

import json

import pytest
from kernel_secrets import FILES, MANIFEST, VALUE


@pytest.fixture
def lab(project, make_extension):
    project.ok("install", source=str(make_extension(files=FILES, **MANIFEST)))
    for folder in ("a", "b"):
        project.ok("connect", extension="sample", folder=folder)
    return project


@pytest.fixture
def store(lab, tmp_path):
    """Store a secret the way a person does from a file."""
    def put(name: str = "api-key", value: str = VALUE, **args) -> dict:
        source = tmp_path / "elsewhere/typed"
        source.write_text(value, encoding="utf-8")
        try:
            return lab.ok("set-secret", name=name, from_file=str(source), **args)
        finally:
            source.unlink()
    return put


@pytest.fixture
def ready(lab, store):
    """The instance ``a`` may use its key."""
    store()
    lab.ok("allow-secret", instance="a", need="api-key")
    return lab


@pytest.fixture
def use(lab):
    """Call the operation as an agent; return the whole answer."""
    numbers = iter(range(1000))

    def run(do: str = "look", address: str = "a", operation: str = "use", **args) -> dict:
        return lab.call("call", human=False, address=address, operation=operation, inputs={"do": do},
                        request_id=args.pop("request_id", f"r{next(numbers)}"), **args)
    return run


@pytest.fixture
def bind(lab):
    """Write the secrets of an instance into its configuration."""
    def write(instance: str = "a", extension: str = "sample", **names) -> None:
        lab.write(f"{instance}/instance.yaml", "format: 1\nextension: " + extension + "\nsecrets: "
                  + json.dumps({key.replace("_", "-"): name for key, name in names.items()}) + "\n")
    return write


@pytest.fixture
def needs(lab):
    """Return what ``secrets`` says about the needs of an instance, by name."""
    def read(instance: str = "a") -> dict[str, dict]:
        return {item["need"]: item for item in lab.ok("secrets", human=False, instance=instance)["needs"]}
    return read
