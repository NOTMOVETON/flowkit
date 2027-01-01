"""Connect folders to a project as instances of extensions, and disconnect them."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

from ..errors import KernelError
from ..extensions.approvals import Approvals, approval_command
from ..extensions.contracts import skill_inputs
from ..extensions.model import CORE_ID, Extension
from ..extensions.sources import BUNDLED
from ..extensions.store import ExtensionStore, Installed
from ..fields import is_name, local_name, split_ref
from ..io.files import ensure_dir, list_entries, write_text
from ..io.git import ignored_by_git
from ..io.paths import PROJECT_FILE, join, real_path
from .config import (
    ExtensionPin, InstanceEntry, ProjectConfig, add_instance, instance_path, parse_config, read_config_text,
    remove_instance,
)
from .instance import INSTANCE_FILE, new_instance, parse_instance, read_instance_text, set_description
from .mapfile import MAP_FILE, new_map, render_map
from .pointer import written_by_us
from .tree import Instance, Project, load_pinned, load_project, load_working


@dataclass(frozen=True)
class Connected:
    """The outcome of connecting. ``moved`` maps old to new addresses of other instances."""

    instance: Instance
    reconnected: bool
    moved: dict[str, str]
    notices: tuple[dict[str, str], ...]
    unchanged: bool = False


@dataclass(frozen=True)
class Disconnected:
    """The outcome of disconnecting. ``extension`` names the declaration that nobody needed any more."""

    path: str
    moved: dict[str, str]
    extension: str | None = None


def _choose_pin(reference: str, root: Path, config: ProjectConfig, store: ExtensionStore,
                approvals: Approvals) -> ExtensionPin:
    """Decide which extension files are meant; a choice already made by the project wins."""
    if not is_name(reference.partition("@")[0]):
        folder = Path(os.path.abspath(root / reference))
        identifier = load_working(folder, root, store, approvals).id
        pin = ExtensionPin(identifier, path=Path(os.path.relpath(folder, root)).as_posix())
    else:
        identifier, release = split_ref(reference)
        declared = config.extensions.get(identifier)
        if declared is not None and release is None:
            return declared
        ref = reference if release else store.latest(identifier)
        record = store.index().get(ref)
        if record is None:
            raise store.not_installed(ref)
        pin = recorded_pin(record, root)
    declared = config.extensions.get(identifier)
    if declared is not None and (declared.version != pin.version or (
            pin.path is not None and real_path(root, str(declared.path)) != real_path(root, pin.path))):
        raise KernelError("extension_mismatch", f"The project already uses {declared.path or declared.ref}. "
                          "All instances of an extension share one version.",
                          extension=identifier, declared=declared.path or declared.ref)
    return declared or pin


def recorded_pin(record: Installed, root: Path) -> ExtensionPin:
    """Return how a project declares an installed version: with its source and the digest of its files.

    An extension that comes with FlowKit gets no digest. Its files follow the version of FlowKit, which differs
    between machines.
    """
    identifier, release = split_ref(record.ref)
    source = portable_source(record, root)
    return ExtensionPin(identifier, release, source, digest=None if source == BUNDLED else record.digest)


def portable_source(record: Installed, root: Path) -> str:
    """Return the source to write into a project, with a folder relative to it where that may help elsewhere.

    This is a folder inside the project, or one that a person named by a relative path, such as a
    checkout next to the project. Any other folder stays absolute.
    """
    if os.path.isabs(record.source) and (record.relative or Path(record.source).is_relative_to(root)):
        return Path(os.path.relpath(record.source, root)).as_posix()
    return record.source


def _content(project: Project, path: str, existing: list[str]) -> list[str]:
    """Choose the entries of a folder that a person put there for themselves.

    FlowKit's own files, folders of other instances, what git ignores and empty folders are none.
    """
    root, folder = project.root, project.root / path
    own = {folder / INSTANCE_FILE, folder / MAP_FILE, root / PROJECT_FILE,
           *(root / file for file in written_by_us(root)),
           *(root / other for other in project.addresses if other != path)}
    hidden = ignored_by_git(root)

    def counts(entry: str) -> bool:
        place = root / entry
        if place in own or entry in hidden:
            return False
        return (not place.is_dir() or place.is_symlink()
                or any(counts(join(entry, inner)) for inner in list_entries(root, entry)))
    return [entry for entry in existing if counts(join(path, entry))]


def _notices(instance: Instance, existing: list[str], content: list[str], core: Extension, approvals: Approvals,
             ) -> tuple[dict[str, str], ...]:
    notices = [{"code": warning.code, "message": warning.message} for warning in instance.warnings]
    extension = instance.extension
    if not approvals.code_approved(extension):
        notices.append({"code": "code_not_approved", "message": f"The code of {extension.id} will not run until a "
                        f"person runs: {approval_command(extension)}"})
    for skill in extension.manifest["skills"]:
        contract = skill_inputs(extension, skill, core)
        for name, source in contract.system.items():
            fact = source.removeprefix("instance.project.")
            if fact != source and name in contract.schema["required"] and fact not in instance.facts:
                notices.append({"code": "missing_fact", "message":
                                f"Skill {skill} needs project.{fact} in {join(instance.path, INSTANCE_FILE)}."})
    used = [key for key, place in instance.places.items()
            if place.parent == instance.folder and place.name in existing]
    if used:
        notices.append({"code": "existing_place", "message": "These folders existed before and now hold FlowKit's own "
                        f"files: {', '.join(used)}. Set places in {INSTANCE_FILE} to use others."})
    if content:
        notices.append({"code": "existing_content", "message":
                        "The folder already had files. Nothing was moved; describe its folders and notes in the map."})
    return tuple(notices)


def check_install_pin(config: ProjectConfig, extension: Extension) -> None:
    """Require the installed files to agree with any version this project already chose."""
    pin = config.extensions.get(extension.id)
    if pin and pin.ref != extension.ref:
        raise KernelError("extension_mismatch", f"The project uses {pin.path or pin.ref}. "
                          "Connect that version or switch the entire project first.")
    if pin and pin.digest and pin.digest != extension.digest:
        raise KernelError("source_mismatch", f"Use the files recorded for {pin.ref} or publish a new version.")


def connect(root: Path, reference: str, folder: str, name: str | None, store: ExtensionStore,
            approvals: Approvals, description: str | None = None, *, installed: Extension | None = None) -> Connected:
    """Connect ``folder`` as an instance. The caller holds the project lock.

    ``reference`` is ``core``, ``id``, ``id@version`` or the path of a working extension folder
    relative to the project. A folder that already has ``instance.yaml`` is reconnected as is, but
    for a new ``description``. After installation require those exact files and accept an exact repeat.
    """
    path = instance_path(folder, "instance folder")
    if name is not None:
        local_name(name, "instance name")
    text = read_config_text(root)
    config = parse_config(text)
    if installed is not None:
        check_install_pin(config, installed)
    before = load_project(root, store, approvals, config=config)
    if path in before.addresses:
        if installed is not None:
            current = before.instances.get(before.addresses[path])
            if (current is not None and current.extension.origin == "installed"
                    and current.extension.ref == installed.ref
                    and current.extension.digest == installed.digest
                    and (name is None or current.address.split(".")[-1] == name)
                    and (description is None or current.config.description == description)):
                return Connected(current, False, {}, (), unchanged=True)
        raise KernelError("already_connected", f"{path} is already connected.", path=path)
    if reference == CORE_ID:
        pin, extension = None, store.core
    else:
        pin = _choose_pin(reference, root, before.config, store, approvals)
        extension = load_pinned(pin, root, store, approvals)
        if installed is not None and extension.digest != installed.digest:
            raise KernelError("extension_integrity", f"{installed.ref} changed. Check its files and install again.")

    existing = [entry for entry in list_entries(root, path) if not entry.startswith(".")]
    reconnected = INSTANCE_FILE in existing
    written = read_instance_text(root, path) if reconnected else new_instance(extension.id)
    created = written if description is None else set_description(written, description)
    own = parse_instance(created, join(path, INSTANCE_FILE))
    if own.extension != extension.id:
        raise KernelError("extension_mismatch", f"{path} is an instance of {own.extension}, not {extension.id}.",
                          path=path, expected=extension.id, actual=own.extension)

    updated = add_instance(text, InstanceEntry(path, name), pin)
    after = load_project(root, store, approvals, config=parse_config(updated), pending={path: own})
    instance = _checked(after, before, path)

    content = _content(after, path, existing)
    ensure_dir(root, path)
    if created != written or not reconnected:
        write_text(root, join(path, INSTANCE_FILE), created, exclusive=not reconnected)
    if not reconnected:
        if any(instance.config.state.get(part, True) for part in extension.manifest["state"]):
            ensure_dir(root, join(path, "state"))
    if MAP_FILE not in existing:
        write_text(root, join(path, MAP_FILE), render_map(new_map(extension.manifest["layout"])), exclusive=True)
    write_text(root, PROJECT_FILE, updated)
    return Connected(instance, reconnected, moved_addresses(before, after),
                     () if reconnected else _notices(instance, existing, content, store.core, approvals))


def _checked(after: Project, before: Project, path: str) -> Instance:
    """Return the new instance, refusing a connection that breaks it or an existing one."""
    for broken in after.broken.values():
        if broken.path == path or broken.path in {item.path for item in before.instances.values()}:
            raise broken.error
    return next(item for item in after.instances.values() if item.path == path)


def disconnect(root: Path, address: str, store: ExtensionStore, approvals: Approvals) -> Disconnected:
    """Remove an instance from ``flowkit.yaml``; its folder stays. The caller holds the lock.

    Its extension leaves the file too unless another instance still needs the declaration.
    """
    done, updated = plan_disconnect(root, address, store, approvals)
    write_text(root, PROJECT_FILE, updated)
    return done


def plan_disconnect(root: Path, address: str, store: ExtensionStore, approvals: Approvals) -> tuple[Disconnected, str]:
    """Check that an instance can leave the project. Return what changes and the new text of ``flowkit.yaml``."""
    text = read_config_text(root)
    before = load_project(root, store, approvals, config=parse_config(text))
    path = before.path_of(address)
    own = before.broken[address].extension_id if address in before.broken else before.instance(address).extension.id
    unused = own if own in before.config.extensions and not _needed(own, before, address) else None
    updated = remove_instance(text, path, unused)
    after = load_project(root, store, approvals, config=parse_config(updated))
    return Disconnected(path, moved_addresses(before, after), unused), updated


def _needed(extension: str, project: Project, leaving: str) -> bool:
    """Tell whether another instance belongs to an extension or has a route to it.

    An instance file that cannot be read might need any extension.
    """
    prefix = f"ext:{extension}."
    others = [item for address, item in project.instances.items() if address != leaving]
    targets = [target for item in others for rules in item.config.skills.values() for target in rules.use.values()]
    targets += [route["target"] for item in others for skill in item.extension.manifest["skills"].values()
                for route in skill["use"].values()]
    broken = [item.extension_id for address, item in project.broken.items() if address != leaving]
    return (extension in {item.extension.id for item in others} or extension in broken or None in broken
            or any(target.startswith(prefix) for target in targets))


def moved_addresses(before: Project, after: Project) -> dict[str, str]:
    """Compare the addresses of folders connected both before and after a change."""
    old, new = before.addresses, after.addresses
    return {old[path]: new[path] for path in old.keys() & new.keys() if old[path] != new[path]}
