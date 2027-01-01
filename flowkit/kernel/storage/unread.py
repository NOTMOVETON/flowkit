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
            item = Unread(address, error, file)
            result.append(Unread(address, broken.error, file) if broken is not None
                          and _same_reason(item, broken.error) else item)
    return result


def unread(storage: Storage, *, reported_broken: bool = False) -> list[Unread]:
    """Return unreadable references, omitting reasons already reported as broken when requested."""
    damaged = [*unread_maps(storage), *(item for item in storage.held() if isinstance(item, Unread))]
    broken = {address: item.error for address, item in storage.project.broken.items()}
    if reported_broken:
        return [item for item in damaged if item.address not in broken or not _same_reason(item, broken[item.address])]
    known = {item.address for item in damaged if item.address in broken and _same_reason(item, broken[item.address])}
    return damaged + [Unread(address, error) for address, error in broken.items() if address not in known]


def _same_reason(item: Unread, reason: KernelError) -> bool:
    """Tell whether the unreadable file and the broken instance report the same problem."""
    if item.error.code == reason.code and item.error.message == reason.message:
        return True
    if item.file is None or item.file not in (reason.details.get("source"), reason.details.get("path")):
        return False
    # Reading work files reports invalid_state with the underlying error under "reason".
    cause = item.error.details.get("reason")
    return item.error.code == reason.code or (isinstance(cause, dict) and cause.get("code") == reason.code)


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
