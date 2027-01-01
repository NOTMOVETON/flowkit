"""Build and validate a prospective extension without installing it or running its code."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from ..errors import KernelError
from ..fields import version, version_key
from ..io import yaml
from ..io.files import checked_path, read_text, write_text
from .model import MANIFEST_FILE, Extension
from .store import ExtensionStore, folder_digest

BUMPS = ("major", "minor", "patch")


def next_version(current: str, to: str | None, bump: str | None) -> str:
    """Choose one strictly newer exact version, resetting the parts below a bump."""
    if (to is None) == (bump is None) or (bump is not None and bump not in BUMPS):
        raise KernelError("invalid_request", "Choose either --to X.Y.Z or --bump major, minor or patch.")
    try:
        parts = version_key(current)
        if bump is not None:
            index = BUMPS.index(bump)
            numbers = list(parts)
            numbers[index] += 1
            numbers[index + 1:] = [0] * (2 - index)
            return ".".join(map(str, numbers))
        release = version(to, "to")
        if version_key(release) > parts:
            return release
    except ValueError as exc:
        raise KernelError("invalid_version", "Use shorter numbers in X.Y.Z.") from exc
    raise KernelError("invalid_version", f"Choose a version newer than {current}.", current=current)


def _candidate(store: ExtensionStore, stage: Path, edited: str) -> Extension:
    write_text(stage, MANIFEST_FILE, edited)
    extension = store.load_folder(stage)
    if extension.ref in store.index():
        raise KernelError("version_conflict", f"{extension.ref} is already installed. Choose another id or version.",
                          extension=extension.ref)
    return extension


def fill_template(store: ExtensionStore, template: Path, stage: Path, identifier: str, description: str) -> str:
    """Copy the bundled authoring template as data and validate the filled folder."""
    folder_digest(template, copy_to=stage)
    text = read_text(stage, MANIFEST_FILE)
    edited = yaml.edit(text, lambda data: data.update(id=identifier, description=description),
                       source=MANIFEST_FILE)
    return _candidate(store, stage, edited).ref


def prepare_version(store: ExtensionStore, root: Path, folder: Path, to: str | None, bump: str | None,
                    *, check: bool) -> tuple[str, str]:
    """Validate a staged release and publish only the edited manifest, unless previewing."""
    checked_path(folder, directory=True)
    path = (folder / MANIFEST_FILE).relative_to(root).as_posix()
    with TemporaryDirectory(prefix=".flowkit-version-") as temporary:
        stage = Path(temporary)
        folder_digest(folder, copy_to=stage)
        original = read_text(stage, MANIFEST_FILE)
        current = store.load_folder(stage)
        release = next_version(current.version, to, bump)
        edited = yaml.replace_string(original, "version", release, source=MANIFEST_FILE)
        candidate = _candidate(store, stage, edited)
        if read_text(root, path, reject_hardlinks=True) != original:
            raise KernelError("edit_failed", "The manifest changed. Review it and try again.", path=path)
        if not check:
            write_text(root, path, edited)
        return current.ref, candidate.ref
