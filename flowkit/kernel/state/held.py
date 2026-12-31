"""The note references that works keep, for the storage area: listing and correcting them."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator

from ..errors import KernelError
from ..io import yaml
from ..project.instance import load_instance
from ..project.tree import Project
from ..storage.refs import parse_ref
from ..storage.relink import Correction, Rewritten
from ..storage.service import HeldRef
from .closing import ARCHIVE_FILE, read_archive
from .kinds import part_text, read_part
from .parts import Part, parts_of
from .work_rules import Works, works_file


def held_refs(project: Project) -> Iterator[HeldRef]:
    """List the materials of all works, live and closed; closed ones pin editions."""
    for part in _live(project):
        yield from _materials(part.instance.address, "work", read_part(project.root, part))
    for address, place in _archives(project):
        yield from _materials(address, "closed work", read_archive(project.root, place))


def rewrite_refs(project: Project, change: Correction) -> Iterator[Rewritten]:
    """Correct the materials of all works, live and closed, after an address or an id changed."""
    for part in _live(project):
        works, count = _corrected(read_part(project.root, part), change, part.instance.address)
        if count:
            yield Rewritten(part.instance.address, "works", part.file, part_text(part, works), count)
    for address, place in _archives(project):
        works, count = _corrected(read_archive(project.root, place), change, address)
        if count:
            yield Rewritten(address, "closed works", place / ARCHIVE_FILE, yaml.dump(works_file(works)), count)


def _live(project: Project) -> Iterator[Part]:
    """List the parts with live works, also those switched off, because their files remain."""
    for instance in project.instances.values():
        yield from (part for part in parts_of(instance, disabled=True).values() if part.kind == "works")


def _archives(project: Project) -> Iterator[tuple[str, Path]]:
    """List the archive folder of every instance, working or broken, by address."""
    for instance in project.instances.values():
        yield instance.address, instance.places["archive"]
    for broken in project.broken.values():
        yield broken.address, _archive_place(project.root, broken.path)


def _corrected(works: Works, change: Correction, address: str) -> tuple[Works, int]:
    result, total = dict(works), 0
    for name, record in works.items():
        materials, count = change.rewrite(record.get("materials", ()), address)
        if count:
            result[name], total = {**record, "materials": materials}, total + count
    return result, total


def _materials(address: str, kind: str, works: Works) -> Iterator[HeldRef]:
    for name, record in works.items():
        for text in record.get("materials", ()):
            yield HeldRef(address, parse_ref(text), f"{kind} {address}: {name}")


def _archive_place(root: Path, path: str) -> Path:
    """Return the archive of an instance that cannot be loaded, the default one if its file is unreadable."""
    try:
        place = load_instance(root, path).places["archive"]
    except KernelError:
        place = "archive"
    return Path(os.path.abspath(root / path / place))
