"""References to notes: ``[address:]id[@edition]``."""

from __future__ import annotations

from dataclasses import dataclass, replace
import re

from ..errors import KernelError
from ..fields import is_local_name

NOTE_ID = re.compile(r"[^\W_][\w-]{0,79}")
_EDITION = re.compile(r"[1-9][0-9]*")


@dataclass(frozen=True)
class Ref:
    """A parsed reference. Without an address it means the instance it is written in."""

    id: str
    address: str | None = None
    edition: int | None = None

    def __str__(self) -> str:
        prefix = f"{self.address}:" if self.address else ""
        return prefix + self.id + (f"@{self.edition}" if self.edition else "")

    def seen_from(self, address: str) -> Ref:
        """Write the reference as it looks inside the instance at ``address``."""
        return replace(self, address=None) if self.address == address else self


def parse_ref(value: object) -> Ref:
    """Read a reference without looking up what it names."""
    text = value if isinstance(value, str) else ""
    prefix, colon, rest = text.rpartition(":")
    note_id, at, edition = rest.partition("@")
    if (not NOTE_ID.fullmatch(note_id) or (at and not _EDITION.fullmatch(edition))
            or (colon and not all(is_local_name(part) for part in prefix.split(".")))):
        raise KernelError("invalid_note_reference", f"Expected [address:]id[@edition], not {value!r}.",
                          reference=value)
    return Ref(note_id, prefix or None, int(edition) if at else None)
