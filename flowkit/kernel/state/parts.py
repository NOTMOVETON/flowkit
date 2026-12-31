"""The state parts an instance has, and what every kind of part must provide."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping, Protocol

from ..errors import KernelError
from ..project.tree import Instance
from .ops import Op

if TYPE_CHECKING:
    from .api import StateService


@dataclass(frozen=True)
class Part:
    """One state part of one instance as its extension declares it."""

    instance: Instance
    name: str
    declaration: Mapping[str, Any]

    @property
    def kind(self) -> str:
        """Name of the kind that understands the content."""
        return self.declaration["kind"]

    @property
    def file(self) -> Path:
        """Where the part lies. The file is absent while the part is empty."""
        return self.instance.places["state"] / self.declaration["file"]


@dataclass(frozen=True)
class Update:
    """The fields of one record, or of a whole document, before and after a change.

    ``before`` is ``None`` for a record that does not exist yet. ``touched`` names the first
    segment of every changed field.
    """

    record: str | None
    before: dict[str, Any] | None
    after: dict[str, Any]
    touched: frozenset[str] = field(default_factory=frozenset)


class Kind(Protocol):
    """How one kind of part is stored, checked and changed.

    The content of a part is a plain mapping: what an operation gets and may replace.
    """

    @property
    def contract(self) -> str | None:
        """The field of a declaration in a manifest that names the contract; ``None`` for a kind without one."""

    @property
    def nested(self) -> bool:
        """Whether a dot in a field name leads into inner mappings."""

    def load(self, part: Part, data: dict[str, Any]) -> dict[str, Any]:
        """Turn the YAML of the file into content."""

    def dump(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        """Turn content into the YAML of the file, with keys in a stable order."""

    def validate(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        """Check complete content that came from an operation and return it normalized."""

    def record_path(self, part: Part, record: str | None) -> tuple[str, ...]:
        """Return where the fields of a record lie in the content."""

    def prepare(self, part: Part, op: Op) -> Op:
        """Check a change by itself and return it normalized."""

    def commit(self, state: StateService, part: Part, update: Update) -> dict[str, Any]:
        """Check the changed fields, write them and return what else to report.

        ``status`` and ``fields`` in the answer replace the usual ones, for example when the
        record is not there any more.
        """


def parts_of(instance: Instance, *, disabled: bool = False) -> dict[str, Part]:
    """Return the parts of an instance by name, normally without those it switched off."""
    return {name: Part(instance, name, node) for name, node in instance.extension.manifest["state"].items()
            if disabled or instance.config.state.get(name, True)}


def part_of(instance: Instance, name: str) -> Part:
    """Return one part that the extension declares and the instance has not switched off."""
    if name not in instance.extension.manifest["state"]:
        raise KernelError("unknown_part", f"{instance.extension.id} has no state part {name!r}.", part=name,
                          known=sorted(parts_of(instance)))
    if not instance.config.state.get(name, True):
        raise KernelError("part_disabled", f"{instance.address} has switched the state part {name} off.", part=name)
    return Part(instance, name, instance.extension.manifest["state"][name])


def works_part(instance: Instance) -> Part:
    """Return the part with the works of an instance."""
    declared = parts_of(instance, disabled=True).values()
    name = next((part.name for part in declared if part.kind == "works"), None)
    if name is None:
        raise KernelError("unknown_part", f"{instance.extension.id} keeps no works.", address=instance.address)
    return part_of(instance, name)


def find_part(instance: Instance, item: str) -> tuple[Part, str]:
    """Resolve ``part[.rest]`` and return the part and the rest, which may be empty."""
    name, _, rest = item.partition(".")
    return part_of(instance, name), rest
