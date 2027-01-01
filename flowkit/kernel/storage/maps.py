"""The maps of all instances of a project, read through a machine-local cache."""

from __future__ import annotations

import json
from typing import Any, Mapping, Sequence

from ..errors import KernelError
from ..io import yaml
from ..io.content import digest_of
from ..io.files import read_bytes, read_text, write_text
from ..io.kept import Kept
from ..io.paths import join
from ..project.mapfile import MAP_FILE
from ..project.tree import Instance, Project
from .map import InstanceMap, parse_map
from .model import MapObserver

CACHE = ".flowkit/maps.json"
_CACHE_FORMAT = 1


class ProjectMaps:
    """Maps as they were when first asked for. Build a new object inside the project lock to write.

    The cache holds the parsed content of every map next to the digest of the file it came from,
    so that questions about the whole project do not read all YAML again. A long-lived process also keeps the maps
    themselves in ``kept``, as long as their files have the same digests.
    """

    def __init__(self, project: Project, kept: Kept, observers: Sequence[MapObserver] = ()) -> None:
        self.project = project
        self._observers = tuple(observers)
        self._latest: dict[str, tuple[str, InstanceMap]] = kept.get(("maps", str(project.root)), dict)
        self._maps: dict[str, InstanceMap] = {}
        self._errors: dict[str, KernelError] | None = None

    def of(self, instance: Instance) -> InstanceMap:
        """Return the map of one instance, read from disk. A missing file is an empty map."""
        if instance.address not in self._maps:
            source = join(instance.path, MAP_FILE)
            try:
                data = yaml.load(read_text(self.project.root, source), source=source)
            except KernelError as exc:
                if exc.code != "missing_file":
                    raise
                self._maps[instance.address] = InstanceMap()
            else:
                self._maps[instance.address] = parse_map(data, source)
        return self._maps[instance.address]

    def save(self, instance: Instance, content: InstanceMap) -> None:
        """Write a changed map. The caller holds the project lock since before the map was read."""
        # Git does not take this lock. It can replace the map between our read and write.
        write_text(self.project.root, join(instance.path, MAP_FILE), content.render())
        self.replaced({instance.address: content})

    def replaced(self, contents: Mapping[str, InstanceMap]) -> None:
        """Take note of maps, by address, that were written together with other files."""
        self._maps.update(contents)
        for observer in self._observers if contents else ():
            observer(self.project, contents)

    def all(self) -> Mapping[str, InstanceMap]:
        """Return every readable map by address, also those of broken instances."""
        self._load_all()
        return self._maps

    @property
    def errors(self) -> Mapping[str, KernelError]:
        """Return why some maps could not be read, by address."""
        return self._load_all()

    def _load_all(self) -> dict[str, KernelError]:
        if self._errors is None:
            self._errors = {}
            if self._load_latest():
                return self._errors
            before = self._read_cache()
            cache = {}
            for path, address in self.project.addresses.items():
                try:
                    cache[path] = self._cached(path, address, before.get(path))
                except KernelError as exc:
                    if exc.code != "missing_file" or address not in self.project.instances:
                        self._errors[address] = exc
                    else:
                        self._maps.setdefault(address, InstanceMap())
            if cache != before:
                self._write_cache(cache)
        return self._errors

    def _load_latest(self) -> bool:
        """Take all maps from this process if none of their files has changed."""
        found = {}
        for path, address in self.project.addresses.items():
            digest, content = self._latest.get(path, ("", InstanceMap()))
            try:
                if digest_of(read_bytes(self.project.root, join(path, MAP_FILE))) != digest:
                    return False
            except KernelError as exc:
                if exc.code != "missing_file" or address not in self.project.instances:
                    return False
                content = InstanceMap()
            found[address] = content
        for address, content in found.items():
            self._maps.setdefault(address, content)
        return True

    def _cached(self, path: str, address: str, known: Any) -> dict[str, Any]:
        """Load one map unless it is loaded already and return its cache record."""
        source = join(path, MAP_FILE)
        data = read_bytes(self.project.root, source)
        digest = digest_of(data)
        if isinstance(known, dict) and known.get("digest") == digest and isinstance(known.get("map"), dict):
            try:
                self._remember(path, address, digest, parse_map(known["map"], source))
                return known
            except KernelError:
                pass  # A damaged cache record is replaced below.
        try:
            text = data.decode("utf-8")
        except UnicodeError as exc:
            raise KernelError("invalid_utf8", f"Expected UTF-8 text: {source}", path=source) from exc
        content = parse_map(yaml.load(text, source=source), source)
        self._remember(path, address, digest, content)
        return {"digest": digest, "map": content.as_dict()}

    def _remember(self, path: str, address: str, digest: str, content: InstanceMap) -> None:
        self._maps.setdefault(address, content)
        self._latest[path] = digest, content

    def _read_cache(self) -> dict[str, Any]:
        try:
            data = json.loads(read_text(self.project.root, CACHE))
        except (KernelError, ValueError, RecursionError):
            return {}
        maps = data.get("maps") if isinstance(data, dict) and data.get("format") == _CACHE_FORMAT else None
        return maps if isinstance(maps, dict) else {}

    def _write_cache(self, maps: dict[str, Any]) -> None:
        try:
            write_text(self.project.root, CACHE, json.dumps({"format": _CACHE_FORMAT, "maps": maps},
                                                            ensure_ascii=False))
        except KernelError:
            pass  # Without a cache the next command reads the maps again.
