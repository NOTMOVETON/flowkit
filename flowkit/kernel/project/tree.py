"""The instances of a project: discovery, addresses, visibility and isolation of broken ones."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
import shlex
from typing import Mapping

from ..errors import KernelError
from ..extensions.approvals import Approvals
from ..extensions.manifest import parse_external
from ..extensions.model import CORE_ID, Extension
from ..extensions.store import ExtensionStore
from ..fields import is_local_name
from ..io import yaml
from ..io.files import checked_path, list_entries, read_text
from ..io.paths import SECRETS_FOLDER, among_secrets, contains, join, real_path
from .config import ExtensionPin, ProjectConfig, load_config
from .instance import InstanceConfig, check_instance, load_instance, resolve_facts, resolve_places
from .locations import Locations
from .mapfile import MAP_FILE
from .moved import explain_missing

# Address of an unreadable instance at the project root: its default name is unknown.
UNKNOWN_ROOT = "."


@dataclass(frozen=True)
class Instance:
    """A working instance bound to its extension.

    ``places`` holds absolute state and archive folders. ``facts`` holds absolute paths from
    ``project``; facts that cannot be used are left out and explained in ``warnings``.
    """

    address: str
    path: str
    folder: Path
    config: InstanceConfig
    extension: Extension
    places: Mapping[str, Path]
    facts: Mapping[str, Path] = field(default_factory=dict)
    warnings: tuple[KernelError, ...] = ()

    @property
    def description(self) -> str:
        """The instance's own description, else that of the extension.

        Core describes only itself, so an instance of Core without a description is just a folder of notes.
        """
        if self.config.description or self.extension.id != CORE_ID:
            return self.config.description or self.extension.description
        return "Notes in the project folder" if self.path == "." else f"Notes in {self.path}"


@dataclass(frozen=True)
class BrokenInstance:
    """A connected instance that cannot be used, and why."""

    address: str
    path: str
    extension_id: str | None
    error: KernelError


@dataclass(frozen=True)
class Target:
    """What an address with a skill means. ``instance`` is absent for ``ext:<id>.<skill>``."""

    instance: Instance | None
    extension_id: str
    skill: str


@dataclass(frozen=True)
class Project:
    """A loaded project."""

    root: Path
    config: ProjectConfig
    core: Extension
    instances: Mapping[str, Instance]
    broken: Mapping[str, BrokenInstance]

    @property
    def addresses(self) -> dict[str, str]:
        """Addresses of all connected folders, working or broken, by path."""
        return {**{item.path: item.address for item in self.instances.values()},
                **{item.path: item.address for item in self.broken.values()}}

    def instance(self, address: str) -> Instance:
        """Return the working instance at an address."""
        if address in self.instances:
            return self.instances[address]
        broken = self.broken.get(address)
        if broken is not None:
            raise KernelError("broken_instance", f"{address} is disabled: {broken.error.message}",
                              address=address, reason=broken.error.as_dict())
        raise KernelError("unknown_instance", f"No instance has the address {address!r}.", address=address,
                          known=sorted({*self.instances, *self.broken}))

    def path_of(self, address: str) -> str:
        """Return the folder of a connected instance, working or broken."""
        found = self.broken.get(address) or self.instance(address)
        return found.path

    def owner_of_path(self, path: str, *, but: str | None = None) -> str | None:
        """Return the address of the innermost connected folder around a project path, leaving out ``but``."""
        around = [(folder, address) for folder, address in self.addresses.items()
                  if address != but and contains(folder, path) and folder != path]
        return max(around, key=lambda item: len(item[0]) if item[0] != "." else 0)[1] if around else None

    def split(self, address: str) -> tuple[Instance, str]:
        """Split ``<address>[.<skill>]`` at the longest connected address."""
        if not isinstance(address, str) or not all(is_local_name(part) for part in address.split(".")):
            raise KernelError("invalid_address", f"Expected dotted names, not {address!r}.", address=address)
        known = [item for item in (*self.instances, *self.broken)
                 if address == item or address.startswith(item + ".")]
        if not known:
            return self.instance(address), ""
        prefix = max(known, key=len)
        return self.instance(prefix), address[len(prefix) + 1:]

    def target(self, address: str) -> Target:
        """Understand ``<address>.<skill>`` or ``ext:<extension>.<skill>``."""
        external = parse_external(address)
        if external is not None:
            return Target(None, *external)
        instance, skill = self.split(address)
        return Target(instance, instance.extension.id, skill)

    def visible(self, instance: Instance, extension_id: str) -> bool:
        """Tell whether an extension can be used from an instance. Its own and Core always can."""
        return extension_id in (instance.extension.id, CORE_ID) or instance.config.visibility.allows(extension_id)


def load_working(folder: Path, root: Path, store: ExtensionStore, approvals: Approvals) -> Extension:
    """Load a working folder; when it really lies outside the project it must have been approved."""
    folder = checked_path(real_path(root, folder), directory=True)
    if among_secrets(root, folder):
        raise KernelError("invalid_path", f"An extension cannot lie in {SECRETS_FOLDER}.", path=str(folder))
    if not (folder.is_relative_to(root) or approvals.folder_approved(folder) or approvals.path_allowed(root, folder)):
        raise KernelError("path_not_approved", f"The working folder {folder} lies outside the project. A person can "
                          f"approve it with: flowkit approve --path {shlex.quote(str(folder))}", path=str(folder))
    return store.load_folder(folder)


def load_pinned(pin: ExtensionPin, root: Path, store: ExtensionStore, approvals: Approvals) -> Extension:
    """Load the extension files a project asks for."""
    if pin.path is None:
        try:
            return store.load(pin.ref)
        except KernelError as exc:
            if exc.code != "extension_not_installed" or pin.source is None:
                raise
            raise KernelError(exc.code, f"{pin.ref} is not installed on this machine. A person can run: flowkit sync",
                              **{**exc.details, "command": "flowkit sync"}) from exc
    extension = load_working(root / pin.path, root, store, approvals)
    if extension.id != pin.id:
        raise KernelError("extension_mismatch", f"The working folder of {pin.id} contains {extension.id}.",
                          expected=pin.id, actual=extension.id)
    return extension


def load_declared(identifier: str, root: Path, config: ProjectConfig, store: ExtensionStore,
                  approvals: Approvals) -> Extension:
    """Load Core or an extension that ``flowkit.yaml`` declares."""
    if identifier == CORE_ID:
        return store.core
    pin = config.extensions.get(identifier)
    if pin is None:
        raise KernelError("extension_not_declared", f"flowkit.yaml does not declare {identifier}.",
                          extension=identifier)
    return load_pinned(pin, root, store, approvals)


class _Loader:
    def __init__(self, root: Path, config: ProjectConfig, store: ExtensionStore, approvals: Approvals) -> None:
        self.root = root
        self.config = config
        self.store = store
        self.approvals = approvals
        self.locations = Locations(root, approvals)
        self.extensions: dict[str, Extension | KernelError] = {}

    def extension(self, identifier: str) -> Extension:
        """Load every extension once, also when loading fails."""
        if identifier not in self.extensions:
            try:
                self.extensions[identifier] = load_declared(identifier, self.root, self.config, self.store,
                                                            self.approvals)
            except KernelError as exc:
                self.extensions[identifier] = exc
        found = self.extensions[identifier]
        if isinstance(found, KernelError):
            raise found
        return found

    def bind(self, address: str, path: str, config: InstanceConfig) -> Instance:
        extension = self.extension(config.extension)
        places = resolve_places(config, path, self.locations)
        check_instance(config, path, extension, self.store.core, self.locations)
        self.check_merged(path, places)
        facts, warnings = resolve_facts(config, path, self.locations)
        return Instance(address, path, self.root / path, config, extension, places, facts, tuple(warnings))

    def check_merged(self, path: str, places: Mapping[str, Path]) -> None:
        """Refuse an instance whose map or state holds an unfinished merge; nothing in it can be trusted."""
        files = [join(path, MAP_FILE)]
        for place in places.values():
            if place.is_relative_to(self.root):
                folder = place.relative_to(self.root).as_posix()
                files += [join(folder, name) for name in list_entries(self.root, folder) if name.endswith(".yaml")]
        for file in files:
            try:
                text = read_text(self.root, file)
            except KernelError:
                continue  # Whoever needs the file reports what is wrong with it.
            yaml.check_merged(text, file, _merge_again(file))


def _merge_again(file: str) -> str:
    """Say how a map or state file with the marks of a merge is merged by FlowKit after all."""
    name = shlex.quote(file)
    return (f"In the project folder either run flowkit setup-git and then: git checkout --merge -- {name}. Or write "
            f"the three versions (git show :1:./{name}, :2: and :3:; without the first, an empty file) into files of the "
            f"project, run flowkit merge-file <base> <ours> <theirs> {name} and put the result in its place. If the marks are committed already, keep "
            "what is right in the file and delete the lines with the marks.")


def _addresses(config: ProjectConfig, declared: Mapping[str, InstanceConfig | KernelError]) -> dict[str, str]:
    """Derive ``path -> address`` from the nesting of connected folders."""
    names = {}
    for entry in config.instances:
        own = declared[entry.path]
        if entry.name:
            names[entry.path] = entry.name
        elif entry.path != ".":
            names[entry.path] = PurePosixPath(entry.path).name
        else:
            names[entry.path] = own.extension if isinstance(own, InstanceConfig) else UNKNOWN_ROOT
    addresses: dict[str, str] = {}
    for path in names:
        enclosing = [other for other in names if other not in (".", path) and contains(other, path)]
        address = ".".join(names[item] for item in (*sorted(enclosing, key=len), path))
        if address in addresses.values():
            raise KernelError("invalid_project", f"Two instances have the address {address}. Give one a name.",
                              address=address)
        addresses[path] = address
    return addresses


def _collisions(instances: Mapping[str, Instance], folders: Mapping[str, Path]) -> dict[str, KernelError]:
    """Find instances whose place belongs to another instance, or whose folder lies in a place of another."""
    found = {}
    for instance in instances.values():
        for key, place in instance.places.items():
            owner = next((address for address, folder in folders.items()
                          if place.is_relative_to(folder) and not instance.folder.is_relative_to(folder)), None)
            if owner is not None:
                found[instance.address] = _shared_place(instance, key, place, owner)
    # Whoever reaches into the folder of another instance does not break that one too.
    innocent = [item for item in instances.values() if item.address not in found]
    for instance in innocent:
        for other in innocent:
            if other is instance or other.folder.is_relative_to(instance.folder) and any(
                    other.folder.is_relative_to(place) for place in instance.places.values()):
                continue
            if any(instance.folder.is_relative_to(place) for place in other.places.values()):
                found[instance.address] = KernelError(
                    "invalid_location", f"{instance.path} lies in the state or archive of {other.address}.",
                    path=instance.path, owner=other.address)
                break
            for key, place in instance.places.items():
                if any(place.is_relative_to(theirs) or theirs.is_relative_to(place)
                       for theirs in other.places.values()):
                    found[instance.address] = _shared_place(instance, key, place, other.address)
    return found


def _shared_place(instance: Instance, key: str, place: Path, owner: str) -> KernelError:
    return KernelError("invalid_location", f"places {key} of {instance.address} lies in the folder or in a place of "
                       f"{owner}: {place}", path=str(place), owner=owner)


def load_project(root: Path, store: ExtensionStore, approvals: Approvals, *, config: ProjectConfig | None = None,
                 pending: Mapping[str, InstanceConfig] | None = None, candidate: Extension | None = None) -> Project:
    """Load a project. An instance that cannot be loaded is reported, the others keep working.

    ``config`` and ``pending`` describe a change that is not written yet, to check it first.
    """
    config = load_config(root) if config is None else config
    declared: dict[str, InstanceConfig | KernelError] = {}
    for entry in config.instances:
        try:
            declared[entry.path] = (pending or {}).get(entry.path) or load_instance(root, entry.path)
        except KernelError as exc:
            declared[entry.path] = exc
    loader = _Loader(root, config, store, approvals)
    if candidate is not None:
        loader.extensions[candidate.id] = candidate
    instances: dict[str, Instance] = {}
    broken: dict[str, BrokenInstance] = {}
    addresses = _addresses(config, declared)
    entries = {entry.path: entry for entry in config.instances}
    for path, address in addresses.items():
        own = declared[path]
        try:
            if isinstance(own, KernelError) and own.code == "missing_file":
                raise explain_missing(root, config, entries[path], address)
            if isinstance(own, KernelError):
                raise own
            instances[address] = loader.bind(address, path, own)
        except KernelError as exc:
            broken[address] = BrokenInstance(address, path, getattr(own, "extension", None), exc)
    folders = {address: root / path for path, address in addresses.items()}
    for address, error in _collisions(instances, folders).items():
        broken[address] = BrokenInstance(address, instances[address].path, instances[address].extension.id, error)
    return Project(root, config, store.core,
                   {address: item for address, item in instances.items() if address not in broken}, broken)
