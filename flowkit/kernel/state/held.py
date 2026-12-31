"""The note references that works keep, for the storage area."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator

from ..errors import KernelError
from ..project.instance import load_instance
from ..project.tree import Project
from ..storage.refs import parse_ref
from ..storage.service import HeldRef
from .closing import read_archive
from .kinds import read_part
from .parts import parts_of
from .work_rules import Works


def held_refs(project: Project) -> Iterator[HeldRef]:
    """List the materials of all works, live and closed; closed ones pin editions.

    Works of a part that is switched off count too, because their files remain.
    """
    for instance in project.instances.values():
        for part in parts_of(instance, disabled=True).values():
            if part.kind == "works":
                yield from _materials(instance.address, "work", read_part(project.root, part))
        yield from _materials(instance.address, "closed work",
                              read_archive(project.root, instance.places["archive"]))
    for broken in project.broken.values():
        yield from _materials(broken.address, "closed work",
                              read_archive(project.root, _archive_place(project.root, broken.path)))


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
