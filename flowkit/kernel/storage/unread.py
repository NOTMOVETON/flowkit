"""What of a project cannot be read, for everyone who has to know all references to a note.

Whoever only looks, or can safely go on, goes on and names these places with :func:`not_checked`. Whoever would
lose a reference asks :func:`require_readable` first.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..io.paths import join
from ..project.mapfile import MAP_FILE
from .model import Unread

if TYPE_CHECKING:
    from .service import Storage


def unread_maps(storage: Storage) -> list[Unread]:
    """Return the maps that cannot be read. One that is missing with its broken instance has no ``file``."""
    result = []
    for address, error in storage.maps.errors.items():
        file, broken = join(storage.project.path_of(address), MAP_FILE), storage.project.broken.get(address)
        if broken is not None and error.code == "missing_file":
            result.append(Unread(address, broken.error))  # Its folder is gone, so there is no file to repair.
        else:
            # What is known of the same file there says more, such as how to finish a merge.
            same = broken is not None and file in broken.error.message
            result.append(Unread(address, broken.error if same else error, file))
    return result


def unread(storage: Storage) -> list[Unread]:
    """Return everything that may hold references and cannot be read.

    Besides damaged files these are broken instances: which state they have, only their extension could tell.
    """
    damaged = [*unread_maps(storage), *(item for item in storage.held() if isinstance(item, Unread))]
    known = {(item.address, item.error.code) for item in damaged}
    return damaged + [Unread(address, broken.error) for address, broken in storage.project.broken.items()
                      if (address, broken.error.code) not in known]


def not_checked(places: list[Unread]) -> dict[str, Any]:
    """Name these places in the one field that every answer has for them; nothing when there are none."""
    return {"not_checked": [item.as_dict() for item in places]} if places else {}


def require_readable(storage: Storage, refusal: str, other_way: str = "") -> None:
    """Refuse a change while a damaged file may name the notes it concerns.

    ``refusal`` says what was not done and ``other_way`` how to do it all the same. A broken instance is no reason to
    refuse, because it must not stop the others; the caller names it.
    """
    damaged = [item for item in unread(storage) if item.file is not None]
    if damaged:
        first, more = damaged[0], f" and {len(damaged) - 1} more" if len(damaged) > 1 else ""
        raise KernelError(first.error.code, f"{refusal}, because {first.file}{more} cannot be read and may refer to "
                          f"it. Repair this first{other_way}. {first.error.message}", **not_checked(damaged))
