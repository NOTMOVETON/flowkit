"""The project file ``flowkit.yaml``, format 2."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path, PurePosixPath
from typing import Any, Mapping

from ..config import PROJECT_SEARCH_SCHEMA
from ..errors import KernelError
from ..extensions.model import CORE_ID
from ..extensions.sources import load_source_yaml
from ..fields import fields, local_name, mapping, name, sequence, string, version
from ..io import yaml
from ..io.files import read_text
from ..io.paths import PRIVATE_FOLDERS, PROJECT_FILE, relative_path
from ..schema import validate
from .locations import TextSource, parse_text_source

FORMAT = 2
_KEYS = ("format", "description", "instructions", "extensions", "instances", "search")


@dataclass(frozen=True)
class ExtensionPin:
    """Which files a project uses for one extension: an installed version or a working folder.

    ``digest`` is that of the files of an installed version; projects from before it was recorded have none.
    """

    id: str
    version: str | None = None
    source: str | None = None
    path: str | None = None
    digest: str | None = None

    @property
    def ref(self) -> str:
        """``id@version`` of an installed extension, plain ``id`` of a working one."""
        return f"{self.id}@{self.version}" if self.version else self.id

    @property
    def portable(self) -> bool:
        """Whether its files can be found on another machine too: an absolute path is of this one only."""
        return not os.path.isabs(self.path or self.source or "")


@dataclass(frozen=True)
class InstanceEntry:
    """A connected folder and the name chosen for it, if any."""

    path: str
    name: str | None = None


@dataclass(frozen=True)
class ProjectConfig:
    """The validated content of ``flowkit.yaml``."""

    description: str | None = None
    instructions: TextSource | None = None
    extensions: Mapping[str, ExtensionPin] = field(default_factory=dict)
    instances: tuple[InstanceEntry, ...] = ()
    search: Mapping[str, Any] = field(default_factory=dict)


def instance_path(value: object, label: str) -> str:
    """Normalize the path of an instance folder inside the project."""
    path = relative_path(value, label)
    if PRIVATE_FOLDERS & set(path.split("/")):
        raise KernelError("invalid_path", f"{label} cannot lie in {' or '.join(sorted(PRIVATE_FOLDERS))}.", path=path)
    return path


def _pin(identifier: str, value: object) -> ExtensionPin:
    label = f"extensions {identifier}"
    name(identifier, "extension id")
    if identifier == CORE_ID:
        raise KernelError("invalid_project", "Core is always available; remove it from extensions.", field=label)
    node = mapping(value, label)
    if "path" in node:
        fields(node, ("path",), label)
        return ExtensionPin(identifier, path=string(node["path"], f"{label} path"))
    fields(node, ("version", "source", "digest"), label, required=("version",))
    source, digest = (string(node[key], f"{label} {key}") if key in node else None for key in ("source", "digest"))
    return ExtensionPin(identifier, version(node["version"], label), source, digest=digest)


def _entry(value: object) -> InstanceEntry:
    if isinstance(value, dict):
        fields(value, ("path", "name"), "instances entry", required=("path",))
        path = instance_path(value["path"], "instance path")
        if "name" in value:
            return InstanceEntry(path, local_name(value["name"], f"name of instance {path}"))
    else:
        path = instance_path(value, "instance path")
    if path != ".":
        local_name(PurePosixPath(path).name, f"name of instance {path} (choose one with name:)")
    return InstanceEntry(path)


def parse_config(text: str) -> ProjectConfig:
    """Validate the text of ``flowkit.yaml``."""
    data = load_source_yaml(text, PROJECT_FILE)
    if type(data.get("format")) is not int or data["format"] != FORMAT:
        raise KernelError("invalid_project", f"{PROJECT_FILE} must declare format: {FORMAT}.", field="format")
    fields(data, _KEYS, PROJECT_FILE)
    entries = tuple(_entry(value) for value in sequence(data.get("instances"), "instances"))
    paths = [entry.path for entry in entries]
    repeated = sorted({path for path in paths if paths.count(path) > 1})
    if repeated:
        raise KernelError("invalid_project", f"Instances are listed twice: {', '.join(repeated)}.", paths=repeated)
    search = mapping(data.get("search"), "search")
    validate(PROJECT_SEARCH_SCHEMA, search, label="search")
    return ProjectConfig(
        description=string(data["description"], "description") if "description" in data else None,
        instructions=parse_text_source(data["instructions"], "instructions") if "instructions" in data else None,
        extensions={key: _pin(key, value) for key, value in mapping(data.get("extensions"), "extensions").items()},
        instances=entries, search=search)


def read_config_text(root: Path) -> str:
    """Read ``flowkit.yaml`` as written."""
    return read_text(root, PROJECT_FILE, reject_hardlinks=True)


def load_config(root: Path) -> ProjectConfig:
    """Read and validate ``flowkit.yaml``."""
    return parse_config(read_config_text(root))


def new_config(description: str | None = None) -> str:
    """The text of ``flowkit.yaml`` for an empty project."""
    return yaml.dump({"format": FORMAT, **({"description": description} if description else {})})


def add_instance(text: str, entry: InstanceEntry, pin: ExtensionPin | None) -> str:
    """Connect an instance and declare its extension, keeping everything a person wrote."""
    def change(data: dict[str, Any]) -> None:
        if pin is not None and pin.id not in (data.get("extensions") or {}):
            values = {"version": pin.version, "source": pin.source, "digest": pin.digest, "path": pin.path}
            if not data.get("extensions"):
                data["extensions"] = {}
            data["extensions"][pin.id] = {key: value for key, value in values.items() if value is not None}
        value = {"path": entry.path, "name": entry.name} if entry.name else entry.path
        if data.get("instances"):
            data["instances"].append(value)
        else:
            data["instances"] = [value]
    return yaml.edit(text, change, source=PROJECT_FILE)


def pin_version(text: str, pin: ExtensionPin) -> str:
    """Declare another version of an extension, where it comes from and its files, keeping everything else."""
    def change(data: dict[str, Any]) -> None:
        node = data["extensions"][pin.id]
        node["version"] = pin.version
        for key, value in (("source", pin.source), ("digest", pin.digest)):
            if value is not None:
                node[key] = value
            else:
                node.pop(key, None)
    return yaml.edit(text, change, source=PROJECT_FILE)


def remove_instance(text: str, path: str, extension: str | None = None) -> str:
    """Disconnect the instance at ``path`` and drop the declaration of ``extension``, keeping everything else."""
    def change(data: dict[str, Any]) -> None:
        index = next(i for i, value in enumerate(data["instances"]) if _entry(value).path == path)
        del data["instances"][index]
        if not data["instances"]:
            del data["instances"]
        if extension is not None:
            del data["extensions"][extension]
            if not data["extensions"]:
                del data["extensions"]
    return yaml.edit(text, change, source=PROJECT_FILE)
