"""The map of an instance: folders and files, format 1. All values are immutable."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
import re
from typing import Any, Iterable, Mapping
import unicodedata

from ..errors import KernelError
from ..fields import fields, mapping, name, on_change, sequence, string
from ..io.paths import SECRETS_FOLDER, contains, relative_path
from ..project.mapfile import FORMAT, render_map
from .refs import NOTE_ID, Ref, parse_ref

DEFAULT_TYPE = "note"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
_ID_LENGTH = 80


@dataclass(frozen=True)
class Folder:
    """What a folder is for."""

    about: str | None = None
    on_change: str | Mapping[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        """Return the written form without empty values."""
        return _present({"about": self.about, "on_change": self.on_change})


@dataclass(frozen=True)
class Entry:
    """What the map says about one file. ``links`` maps relations to written references."""

    id: str
    digest: str
    type: str = DEFAULT_TYPE
    about: str | None = None
    links: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    edition: int = 1
    on_change: str | Mapping[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        """Return the written form without empty values."""
        links = {relation: list(targets) for relation, targets in self.links.items()}
        return _present({"id": self.id, "type": self.type, "about": self.about, "links": links,
                         "edition": self.edition, "digest": self.digest, "on_change": self.on_change})

    def shown(self) -> dict[str, Any]:
        """Return the fields that matter to an agent."""
        return {key: value for key, value in self.as_dict().items() if key != "digest"}


@dataclass(frozen=True)
class InstanceMap:
    """A validated map. Changing it returns a new one."""

    folders: Mapping[str, Folder] = field(default_factory=dict)
    files: Mapping[str, Entry] = field(default_factory=dict)
    ignore: tuple[str, ...] = ()

    @cached_property
    def paths(self) -> Mapping[str, str]:
        """Paths of files by note id."""
        return {entry.id: path for path, entry in self.files.items()}

    @cached_property
    def links(self) -> tuple[tuple[str, str, Ref], ...]:
        """All links as the path of the source, the relation and the target as it is written."""
        return tuple((path, relation, parse_ref(text)) for path, entry in self.files.items()
                     for relation, targets in entry.links.items() for text in targets)

    def locate(self, note: str) -> str:
        """Return the path of a note given by its path or, if no file has that path, by its id."""
        path = note if note in self.files else self.paths.get(note)
        if path is None and "/" in note:
            path = relative_path(note, "note path")
        if path not in self.files:
            raise KernelError("not_registered", f"The map has no note {note!r}. New files need register.", note=note)
        return path  # type: ignore[return-value]

    def below(self, folder: str) -> dict[str, Entry]:
        """Return the entries in a folder, or at that very path, sorted."""
        return {path: entry for path, entry in sorted(self.files.items()) if contains(folder, path)}

    def with_file(self, path: str, entry: Entry, *, moved_from: str | None = None) -> InstanceMap:
        """Add or replace one entry, leaving its previous path when the file moved."""
        files = {key: value for key, value in self.files.items() if key != moved_from}
        return InstanceMap(self.folders, {**files, path: entry}, self.ignore)

    def without_file(self, path: str) -> InstanceMap:
        """Remove one entry."""
        return InstanceMap(self.folders, {key: value for key, value in self.files.items() if key != path}, self.ignore)

    def with_folder(self, path: str, folder: Folder) -> InstanceMap:
        """Add or replace the description of one folder."""
        return InstanceMap({**self.folders, path: folder}, self.files, self.ignore)

    def without_folder(self, path: str) -> InstanceMap:
        """Remove the description of one folder."""
        folders = {key: value for key, value in self.folders.items() if key != path}
        return InstanceMap(folders, self.files, self.ignore)

    def with_ignore(self, patterns: Iterable[str]) -> InstanceMap:
        """Replace the globs of files that are left out."""
        return InstanceMap(self.folders, self.files, tuple(patterns))

    def as_dict(self) -> dict[str, Any]:
        """Return plain data that :func:`parse_map` accepts."""
        return {"format": FORMAT, "ignore": list(self.ignore),
                "folders": {path: folder.as_dict() for path, folder in self.folders.items()},
                "files": {path: entry.as_dict() for path, entry in self.files.items()}}

    def render(self) -> str:
        """Return the canonical text of ``map.yaml``."""
        return render_map(self.as_dict())


def _present(node: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in node.items() if value}


def one_line(value: object, label: str) -> str:
    """Require nonempty text on a single line."""
    if len(string(value, label).splitlines()) != 1:
        raise KernelError("invalid_value", f"Write {label} in one line.", field=label)
    return value  # type: ignore[return-value]


def note_id(value: object) -> str:
    """Require a valid note id."""
    if not isinstance(value, str) or not NOTE_ID.fullmatch(value):
        raise KernelError("invalid_name", f"A note id has at most {_ID_LENGTH} letters, digits, '_' and '-', "
                          f"not {value!r}.", field="id")
    return value


def default_id(path: str, taken: Iterable[str]) -> str:
    """Derive a free id from a file name, for example ``обзор-dds`` from ``Обзор DDS.md``."""
    file_name = path.rpartition("/")[2]
    stem = file_name.rpartition(".")[0] or file_name
    slug = re.sub(r"[^\w-]+", "-", unicodedata.normalize("NFC", stem).lower()).strip("-_")
    return free_id(slug[:_ID_LENGTH].rstrip("-") or DEFAULT_TYPE, taken)


def free_id(base: str, taken: Iterable[str]) -> str:
    """Return an id, with a number at its end when it is taken."""
    used = set(taken)
    result, number = base, 1
    while result in used:
        number += 1
        suffix = f"-{number}"
        result = base[:_ID_LENGTH - len(suffix)] + suffix
    return result


def _path(value: str, label: str) -> str:
    if relative_path(value, label) != value or value == ".":
        raise KernelError("invalid_path", f"Use a normalized path for a {label}, not {value!r}.", path=value)
    if SECRETS_FOLDER in value.split("/"):
        raise KernelError("invalid_path", f"{value} is a secret and never a note. Remove the entry.", path=value)
    return value


def _folder(value: object, label: str) -> Folder:
    node = fields(mapping(value, label), ("about", "on_change"), label)
    return Folder(string(node["about"], f"about of {label}") if "about" in node else None,
                  on_change(node["on_change"], f"on_change of {label}") if "on_change" in node else None)


def _links(value: object, label: str) -> dict[str, tuple[str, ...]]:
    links = {}
    for relation, targets in mapping(value, f"links of {label}").items():
        links[name(relation, f"links of {label}")] = tuple(
            str(parse_ref(target)) for target in sequence(targets, f"links of {label}"))
    return {relation: targets for relation, targets in links.items() if targets}


def _entry(value: object, label: str) -> Entry:
    node = fields(mapping(value, label), ("id", "type", "about", "links", "edition", "digest", "on_change"), label,
                  required=("id", "edition", "digest"))
    if type(node["edition"]) is not int or node["edition"] < 1:
        raise KernelError("invalid_value", f"The edition of {label} must be a positive number.", field=label)
    if not isinstance(node["digest"], str) or not _DIGEST.fullmatch(node["digest"]):
        raise KernelError("invalid_value", f"The digest of {label} must be sha256:<hex>.", field=label)
    return Entry(
        id=note_id(node["id"]), digest=node["digest"], type=name(node.get("type", DEFAULT_TYPE), f"type of {label}"),
        about=string(node["about"], f"about of {label}") if "about" in node else None,
        links=_links(node.get("links"), label), edition=node["edition"],
        on_change=on_change(node["on_change"], f"on_change of {label}") if "on_change" in node else None)


def parse_map(data: dict[str, Any], source: str) -> InstanceMap:
    """Validate the content of a map. ``source`` names the file in errors."""
    try:
        if type(data.get("format")) is not int or data["format"] != FORMAT:
            raise KernelError("invalid_value", f"A map must declare format: {FORMAT}.", field="format")
        fields(data, ("format", "ignore", "folders", "files"), "the map")
        result = InstanceMap(
            {_path(path, "folder"): _folder(value, path) for path, value in mapping(data.get("folders"),
                                                                                   "folders").items()},
            {_path(path, "file"): _entry(value, path) for path, value in mapping(data.get("files"), "files").items()},
            tuple(string(item, "ignore") for item in sequence(data.get("ignore"), "ignore")))
        repeated = sorted({entry.id for path, entry in result.files.items() if result.paths[entry.id] != path})
        if repeated:
            raise KernelError("invalid_value", f"Several files have the id {', '.join(repeated)}.", ids=repeated)
    except KernelError as exc:
        raise KernelError("invalid_map", f"{source}: {exc.message}", path=source, reason=exc.as_dict()) from exc
    return result
