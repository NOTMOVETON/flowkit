"""Temporary projects and extensions. Every test gets its own FlowKit home and no network."""

from __future__ import annotations

from pathlib import Path
import shutil

import pytest
import yaml

from flowkit.kernel import api
from flowkit.kernel.io.paths import UserPaths

MANIFEST = {
    "format": 2, "id": "sample", "version": "1.0.0", "description": "A sample method",
    "requires": {"core": ">=1.0"},
    "entry": "order",
    "assemblies": {"order": "instructions/order.md", "method": "instructions/method.md"},
    "skills": {
        "investigate": {"description": "Answer a question", "inputs": "contracts/brief.yaml",
                        "instructions": "method", "operations": ["record"], "use": {"check": {"target": "check"}}},
        "check": {"description": "Check an answer", "instructions": "instructions/check.md"},
    },
    "operations": {"record": {"description": "Save a source", "inputs": "contracts/record.yaml",
                              "outputs": "contracts/record.yaml", "handler": "scripts/record.py"}},
    "types": {"report": {"description": "A finished answer", "template": "templates/report.md"}},
    "relations": {"supports": {"description": "Evidence", "from": ["core.note"], "to": ["report"]}},
    "layout": {"reports": "Finished reports", "sources": "Source records"},
    "state": {"works": "core.works"},
}
FILES = {
    "instructions/order.md": "Order of work\n",
    "instructions/method.md": "Method\n",
    "instructions/check.md": "Check\n",
    "templates/report.md": "# Report\n",
    "contracts/brief.yaml": (
        "required: [question]\nproperties:\n  question: What to find out\n"
        "  depth: {type: string, enum: [quick, normal, deep]}\n"
        "system: {folder: instance.folder, mode: call.mode}\nsettings: {depth: normal}\n"),
    "contracts/record.yaml": "required: [name]\nproperties: {name: Name of the source}\n",
    "scripts/record.py": "print('{}')\n",
}


def write_extension(folder: Path, *, files: dict[str, str] | None = None, **changes) -> Path:
    """Write the sample extension; keyword arguments replace manifest keys, ``None`` drops one."""
    manifest = {key: value for key, value in {**MANIFEST, **changes}.items() if value is not None}
    for name, text in {**FILES, **(files or {}), "extension.yaml": yaml.safe_dump(manifest, sort_keys=False)}.items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return folder


class Workspace:
    """A project folder driven through ``dispatch`` only."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def call(self, command: str, *, human: bool = True, **args) -> dict:
        return api.dispatch(command, args, session="s1", human=human, root=self.root)

    def ok(self, command: str, *, human: bool = True, **args) -> dict:
        result = self.call(command, human=human, **args)
        assert result["ok"], result
        return result

    def fails(self, command: str, code: str, *, human: bool = True, **args) -> dict:
        result = self.call(command, human=human, **args)
        assert not result["ok"], result
        assert result["error"]["code"] == code, result
        return result["error"]

    def write(self, path: str, text: str) -> Path:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def read(self, path: str) -> str:
        return (self.root / path).read_text(encoding="utf-8")

    def yaml(self, path: str) -> dict:
        return yaml.safe_load(self.read(path))

    def status(self) -> dict:
        return self.ok("status")

    def addresses(self) -> dict[str, str]:
        return {item["path"]: item["address"] for item in self.status()["instances"]}

    def reason(self, address: str) -> str:
        return {item["address"]: item["reason"]["code"] for item in self.status()["broken"]}[address]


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
def user() -> UserPaths:
    return UserPaths.from_environment()


@pytest.fixture
def core():
    return api.Kernel(None, UserPaths.from_environment()).core


@pytest.fixture
def make_extension(tmp_path):
    """Write a variation of the sample extension and return its folder."""
    def make(name: str = "sample-src", **changes) -> Path:
        folder = tmp_path / name
        if folder.exists():
            shutil.rmtree(folder)
        return write_extension(folder, **changes)
    return make


@pytest.fixture
def project(tmp_path) -> Workspace:
    """An approved empty project."""
    workspace = Workspace(tmp_path / "project")
    workspace.ok("init")
    return workspace


@pytest.fixture
def sample(project, make_extension) -> Workspace:
    """An approved project with the sample extension installed but not connected."""
    project.ok("install", source=str(make_extension()))
    return project
