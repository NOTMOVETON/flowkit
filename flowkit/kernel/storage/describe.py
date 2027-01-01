"""Change what the map says about notes and folders, without touching the files."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any, Collection, Mapping, Sequence

from ..errors import KernelError
from ..extensions.checks import RuleInputChecks
from ..fields import on_change
from ..io.paths import relative_path
from ..project.tree import Instance
from . import archive
from .definitions import known_type
from .links import change_of, named, users_of
from .map import Entry, Folder, InstanceMap, note_id, one_line
from .model import Forgotten, Name
from .refs import parse_ref
from .scan import Ignore, ignore_pattern
from .unread import require_readable

if TYPE_CHECKING:
    from .service import Storage

_MAX_USERS = 50


def apply_fields(storage: Storage, instance: Instance, content: InstanceMap, entry: Entry,
                 values: Mapping[str, Any]) -> Entry:
    """Apply the map fields given by an agent. ``None`` or empty text removes an optional one."""
    changes: dict[str, Any] = {}
    if "type" in values:
        changes["type"] = known_type(storage.project, instance, values["type"])
    if "about" in values:
        changes["about"] = one_line(values["about"], "about") if values["about"] else None
    if "on_change" in values:
        changes["on_change"] = _change_rule(storage, instance, values["on_change"])
    if "id" in values and note_id(values["id"]) != entry.id:
        if values["id"] in content.paths:
            raise KernelError("id_taken", f"The id {values['id']} belongs to {content.paths[values['id']]}.",
                              id=values["id"], path=content.paths[values["id"]])
        changes["id"] = values["id"]
    return replace(entry, **changes)


def _change_rule(storage: Storage, instance: Instance, value: Any) -> str | dict[str, Any] | None:
    """Check an ``on_change`` rule; ``None`` removes it."""
    if value is None:
        return None
    rule = on_change(value, "on_change")
    if isinstance(rule, dict) and "operation" in rule:
        extension, operation = instance.extension, rule["operation"]
        if operation not in extension.operations:
            raise KernelError("invalid_value", f"{extension.id} has no operation {operation!r}.",
                              field="on_change", known=sorted(extension.operations))
        if problem := RuleInputChecks(storage.project.core).problem(extension, operation):
            message, fields = problem
            raise KernelError("invalid_value", f"{message} Use a compatible operation or a hint.",
                              field="on_change", operation=operation, fields=fields)
    return rule


def check_rename(storage: Storage, instance: Instance, previous: Entry, new_id: str,
                 former: Name | None = None) -> None:
    """Refuse to change an id that links or other stores use or may use, because they would lose the note.

    ``former`` is the name that a note from another instance still has there.
    """
    if previous.id == new_id:
        return
    if archive.last_edition(storage, instance, new_id):
        raise KernelError("id_taken", f"Old editions of another note are still kept under the id {new_id}.", id=new_id)
    names = dict.fromkeys([(instance.address, previous.id), *([former] if former else [])])
    users = [user for name in names for user in users_of(storage, *name, instance.address)]
    if users:
        raise KernelError("id_in_use", f"The id {previous.id} cannot change while it is used by "
                          f"{named(users)}.", id=previous.id, used_by=users[:_MAX_USERS], count=len(users))
    require_readable(storage, f"The id {previous.id} was not changed")


def _folder_path(storage: Storage, instance: Instance, content: InstanceMap, value: str) -> str | None:
    """Return the normalized path when ``value`` names a folder of the instance."""
    try:
        path = relative_path(value)
    except KernelError:
        return None
    if path in content.folders:
        return path
    if path == "." or path in content.files or not (instance.folder / path).is_dir():
        return None
    return storage.note_path(instance, path)


def describe(storage: Storage, instance: Instance, target: str,
             values: Mapping[str, Any]) -> tuple[str, Entry | Folder]:
    """Change map fields of a note, or describe a folder. A path wins over an equal id."""
    content = storage.maps.of(instance)
    folder = _folder_path(storage, instance, content, target)
    if folder is not None:
        return folder, _describe_folder(storage, instance, content, folder, values)
    path = content.locate(target)
    previous = content.files[path]
    entry = apply_fields(storage, instance, content, previous, values)
    check_rename(storage, instance, previous, entry.id)
    if entry != previous:
        storage.maps.save(instance, content.with_file(path, entry))
        if entry.id != previous.id:
            storage.shadows.rename(instance.address, previous, entry.id)
            storage.renamed({(instance.address, previous.id): (instance.address, entry.id)})
        storage.record([change_of(storage, instance, "described", path, entry, previous)])
    return path, entry


def _describe_folder(storage: Storage, instance: Instance, content: InstanceMap, path: str,
                     values: Mapping[str, Any]) -> Folder:
    extra = sorted(values.keys() - {"about", "on_change"})
    if extra:
        raise KernelError("invalid_request", f"A folder has no {' or '.join(extra)}, only about and on_change.",
                          path=path, fields=extra)
    folder = content.folders.get(path, Folder())
    if "about" in values:
        folder = replace(folder, about=one_line(values["about"], "about"))
    if "on_change" in values:
        folder = replace(folder, on_change=_change_rule(storage, instance, values["on_change"]))
    if folder.about is None:
        raise KernelError("invalid_request", f"Say what the folder {path} is for with about.", path=path)
    if folder != content.folders.get(path):
        storage.maps.save(instance, content.with_folder(path, folder))
    return folder


def forget(storage: Storage, instance: Instance, target: str, *, force: bool = False) -> Forgotten:
    """Remove a note or the description of a folder from the map. Files stay.

    A note that others refer to, or may refer to in a damaged file, stays, unless ``force`` accepts that
    these references lead nowhere.
    """
    content = storage.maps.of(instance)
    folder = target.rstrip("/")
    if folder in content.folders and folder not in content.files:
        storage.maps.save(instance, content.without_folder(folder))
        return Forgotten(folder, None)
    path = content.locate(target)
    entry = content.files[path]
    users = users_of(storage, instance.address, entry.id)
    if users and not force:
        raise KernelError("note_in_use", f"{entry.id} is used by {named(users)}. Remove these references first, "
                          f"with unlink or set <part>.<work> materials-={entry.id}, or use force to leave them "
                          "without a note.", id=entry.id, used_by=users[:_MAX_USERS], count=len(users))
    if not force:
        require_readable(storage, f"{entry.id} was not forgotten", ", or use force to leave such references without a "
                         "note")
    storage.maps.save(instance, content.without_file(path))
    storage.shadows.remove(instance.address, entry.id)
    refs = [parse_ref(text) for targets in entry.links.values() for text in targets]
    change = change_of(storage, instance, "forgotten", path, entry)
    storage.record([change])
    return Forgotten(path, change, tuple(archive.release(storage, instance.address, refs)), tuple(users))


def ignore(storage: Storage, instance: Instance, add: Sequence[str],
           remove: Collection[str]) -> tuple[list[str], list[str]]:
    """Change the ``ignore`` globs. Return them and the registered files they match, which stay registered."""
    content = storage.maps.of(instance)
    patterns = [item for item in dict.fromkeys((*content.ignore, *map(ignore_pattern, add))) if item not in remove]
    if patterns != list(content.ignore):
        storage.maps.save(instance, content.with_ignore(patterns))
    rules = Ignore(patterns)
    return patterns, [path for path in sorted(content.files) if rules.file(path)]
