"""The instances of a project: discovery, addresses, visibility and isolation of broken ones."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path, PurePosixPath
from typing import Mapping

from ..errors import KernelError
from ..extensions.approvals import Approvals
from ..extensions.manifest import parse_external
from ..extensions.model import CORE_ID, Extension
from ..extensions.store import ExtensionStore
from ..fields import is_local_name
from ..io.paths import contains
from .config import ExtensionPin, ProjectConfig, load_config
from .instance import InstanceConfig, check_instance, load_instance, resolve_facts, resolve_places
from .locations import Locations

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
        """The instance's own description, else that of the extension."""
        return self.config.description or self.extension.description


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
    """Load a working folder; outside the project it must have been approved."""
    if not (folder.is_relative_to(root) or approvals.folder_approved(folder) or approvals.path_allowed(root, folder)):
        raise KernelError("path_not_approved", f"The working folder {folder} lies outside the project. A person can "
                          f"approve it with: flowkit approve --path {folder}", path=str(folder))
    return store.load_folder(folder)


def load_pinned(pin: ExtensionPin, root: Path, store: ExtensionStore, approvals: Approvals) -> Extension:
    """Load the extension files a project asks for."""
    if pin.path is None:
        return store.load(pin.ref)
    extension = load_working(Path(os.path.abspath(root / pin.path)), root, store, approvals)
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
        facts, warnings = resolve_facts(config, path, self.locations)
        return Instance(address, path, self.root / path, config, extension, places, facts, tuple(warnings))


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


def load_project(root: Path, store: ExtensionStore, approvals: Approvals, *, config: ProjectConfig | None = None,
                 pending: Mapping[str, InstanceConfig] | None = None) -> Project:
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
    instances: dict[str, Instance] = {}
    broken: dict[str, BrokenInstance] = {}
    for path, address in _addresses(config, declared).items():
        own = declared[path]
        try:
            if isinstance(own, KernelError):
                raise own
            instances[address] = loader.bind(address, path, own)
        except KernelError as exc:
            broken[address] = BrokenInstance(address, path, getattr(own, "extension", None), exc)
    for instance in list(instances.values()):
        owner = next((other for other in instances.values() for place in other.places.values()
                      if other is not instance and instance.folder.is_relative_to(place)), None)
        if owner is not None:
            error = KernelError("invalid_location", f"{instance.path} lies in the state or archive of "
                                f"{owner.address}.", path=instance.path, owner=owner.address)
            broken[instance.address] = BrokenInstance(instance.address, instance.path, instance.extension.id, error)
    return Project(root, config, store.core,
                   {address: item for address, item in instances.items() if address not in broken}, broken)
