"""Which files of an instance folder can be notes."""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath
import re
from typing import Collection, Iterable, Iterator

from ..errors import KernelError
from ..io.paths import PROJECT_FILE, join, relative_path
from ..project.instance import INSTANCE_FILE
from ..project.mapfile import MAP_FILE
from ..project.tree import Instance, Project

# What FlowKit itself keeps in the folder of an instance, at its usual places.
_INSTANCE_NAMES = frozenset({INSTANCE_FILE, MAP_FILE, "state", "archive"})
_WILDCARDS = re.compile(r"\*\*/|\*\*|\*|\?")
_TRANSLATED = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}


def _translate(pattern: str) -> str:
    result, position = "", 0
    for match in _WILDCARDS.finditer(pattern):
        result += re.escape(pattern[position:match.start()]) + _TRANSLATED[match[0]]
        position = match.end()
    return result + re.escape(pattern[position:])


class Ignore:
    """The ``ignore`` globs of a map.

    ``*`` and ``?`` stay within one path segment, ``**`` crosses them. A pattern without ``/``
    matches a file name in any folder; ``name/`` means everything below that folder.
    """

    def __init__(self, patterns: Iterable[str]) -> None:
        full = [pattern + "**" if pattern.endswith("/") else pattern for pattern in patterns]
        self._files = [re.compile(_translate(item if "/" in item else f"**/{item}"), re.DOTALL) for item in full]
        self._folders = [re.compile(_translate(item[:-3]), re.DOTALL) for item in full if item.endswith("/**")]

    def file(self, path: str) -> bool:
        """Tell whether a file is ignored."""
        return any(pattern.fullmatch(path) for pattern in self._files)

    def folder(self, path: str) -> bool:
        """Tell whether everything below a folder is ignored, so that it need not be read."""
        return any(pattern.fullmatch(path) for pattern in self._folders)


def ignore_pattern(value: str) -> str:
    """Require a glob that can match a path in an instance at all."""
    if value.startswith("/") or {".", ".."} & set(value.split("/")):
        raise KernelError("invalid_path", f"Write a glob relative to the instance folder, without ./ or ../, not "
                          f"{value!r}.", path=value)
    return value


def _places(project: Project) -> Iterator[Path]:
    for instance in project.instances.values():
        yield from instance.places.values()


def _nested(project: Project, instance: Instance) -> dict[Path, str]:
    """Return folders of other instances inside this one with their addresses."""
    folders = {project.root / path: address for path, address in project.addresses.items()}
    return {folder: address for folder, address in folders.items()
            if folder != instance.folder and folder.is_relative_to(instance.folder)}


def _is_foreign(instance: Instance, path: str) -> bool:
    """Tell whether a path is a file of FlowKit in a folder that is no connected instance (any more)."""
    parts = path.split("/")
    return any(part in _INSTANCE_NAMES and (instance.folder / "/".join(parts[:index]) / INSTANCE_FILE).is_file()
               for index, part in enumerate(parts) if index)


def _own_files(project: Project, instance: Instance) -> set[Path]:
    return {instance.folder / INSTANCE_FILE, instance.folder / MAP_FILE, project.root / PROJECT_FILE}


def _configured_files(project: Project) -> set[Path]:
    """Return the files that the project and its instances name in their configuration: rules, replaced
    texts and templates. They are given to agents as what they are and need no place in a map."""
    found = [(project.root, project.config.instructions.file if project.config.instructions else None)]
    for instance in project.instances.values():
        config, folder = instance.config, instance.folder
        found += [(folder, source.file) for source in (config.rules, *(rules.add for rules in config.skills.values()))
                  if source is not None]
        found += [(folder, section.get("file")) for rules in config.skills.values()
                  for section in rules.replace.values()]
        found += [(folder, node.get("template")) for node in config.types.values()]
    return {Path(os.path.normpath(folder / file)) for folder, file in found if file is not None}


def scan(project: Project, instance: Instance, ignore: Iterable[str], hidden: Collection[str] = ()) -> list[str]:
    """List the files that may be notes, relative to the instance and sorted.

    Left out are FlowKit's own files and places, files that the configuration names, nested instances,
    names starting with a dot, links, ignored files and names that cannot be written as a path in a map.
    ``hidden`` names more files and folders to leave out, relative to the project.
    """
    rules = Ignore(ignore)
    closed = {*_places(project), *_nested(project, instance)}
    own = _own_files(project, instance) | _configured_files(project)
    found: list[str] = []

    def visit(folder: Path, prefix: str) -> None:
        with os.scandir(folder) as entries:
            children = [entry for entry in entries if not entry.name.startswith(".")]
        # Files of an instance that is not connected are no notes of the one around it.
        foreign = _INSTANCE_NAMES if prefix and any(child.name == INSTANCE_FILE for child in children) else ()
        for child in children:
            path, target = prefix + child.name, folder / child.name
            if child.name in foreign:
                continue
            if hidden and join(instance.path, path) in hidden:
                continue
            if child.is_dir(follow_symlinks=False):
                if target not in closed and not rules.folder(path):
                    visit(target, path + "/")
            elif child.is_file(follow_symlinks=False) and target not in own and not rules.file(path):
                if _writable(path):
                    found.append(path)

    visit(instance.folder, "")
    return sorted(found)


def _writable(path: str) -> bool:
    try:
        path.encode("utf-8")
        return relative_path(path) == path
    except (KernelError, UnicodeError):
        return False


def note_path(project: Project, instance: Instance, value: str, registered: Collection[str]) -> str:
    """Normalize a path given for a note and refuse files that never are notes of the instance.

    A file that was registered before the configuration named it stays the note it is.
    """
    path = relative_path(value, "note path")
    if path == ".":
        raise KernelError("invalid_path", "Name a file or folder inside the instance.", path=path)
    target = instance.folder / path
    for folder, address in sorted(_nested(project, instance).items(), key=lambda item: -len(item[0].parts)):
        if target.is_relative_to(folder):
            raise KernelError("ignored_path", f"{path} belongs to the instance {address}.", path=path, owner=address)
    if (target in _own_files(project, instance) or target.is_symlink() or _is_foreign(instance, path)
            or any(part.startswith(".") for part in path.split("/"))
            or any(target.is_relative_to(place) for place in _places(project))):
        raise KernelError("ignored_path", f"{path} is not a note: it is hidden, a link or belongs to FlowKit itself.",
                          path=path)
    if path not in registered and target in _configured_files(project):
        raise KernelError("ignored_path", f"{path} is not a note: the configuration of the project or an instance uses "
                          "it as rules, a replaced text or a template.", path=path)
    return path


def require_not_ignored(instance: Instance, path: str, patterns: Iterable[str], hidden: Collection[str]) -> None:
    """Refuse a new note that the ``ignore`` globs of its map or the rules of git leave out."""
    if Ignore(patterns).file(path):
        raise KernelError("ignored_path", f"The map ignores {path}. Use force to register it all the same.", path=path,
                          ignore=list(patterns))
    whole = PurePosixPath(join(instance.path, path))
    if any(str(part) in hidden for part in (whole, *whole.parents)):
        raise KernelError("ignored_path", f"git ignores {path}. Use force to register it all the same.", path=path)
