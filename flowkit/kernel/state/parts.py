"""The state parts an instance has, and what every kind of part must provide."""

from __future__ import annotations

from abc import abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping, Protocol, Sequence

from ..errors import KernelError
from ..extensions.state_parts import PartForm
from ..project.tree import Instance
from .merge import MergeForm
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


@dataclass(frozen=True)
class Listed:
    """A record as entries list it.

    They show its fields ``title``, ``status``, ``now``, ``urgent`` and ``after`` as far as it has them, and
    those that are shown count as seen. ``depth`` is how far it lies below others. The entry of the
    project lists the ``active`` ones of all instances.
    """

    name: str
    record: Mapping[str, Any]
    depth: int = 0
    active: bool = False


class Kind(Protocol):
    """How one kind of part is declared, stored, checked, changed, merged and shown.

    The content of a part is a plain mapping: what an operation gets and may replace. A kind derives from
    this class. What has a value or a body here is right for a part that is one document; the rest of
    FlowKit asks only these members and never for the name of a kind.
    """

    form: PartForm = PartForm()
    """What a manifest says about such a part."""
    record: str | None = None
    """What one record is called, such as ``work``, when the content consists of named records."""
    nested: bool = False
    """Whether a dot in a field name leads into inner mappings."""
    removable: bool = False
    """Whether a record can be removed as a whole; :meth:`commit` then gets an update without fields."""
    references: tuple[str, ...] = ()
    """Fields of a record that hold lists of note references. They are corrected when an address or a
    note changes, and a note they name is not forgotten without a question."""
    closes: bool = False
    """Whether the records are works, with the fields and the life of works: a skill is opened for one,
    ``move`` and ``reopen`` take it, sessions see who is busy with it. Closed ones lie in the archive of
    the instance in a file of the same name, where search finds them and they keep the editions they
    refer to."""
    merging: MergeForm = MergeForm()
    """How versions of the content, the file and the archive are merged."""
    listed: bool = False
    """Whether entries list the records; :meth:`overview` chooses and orders them."""

    def load(self, part: Part, data: dict[str, Any]) -> dict[str, Any]:
        """Turn the YAML of the file into content."""
        return data

    def dump(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        """Turn content into the YAML of the file, with keys in a stable order."""
        return content

    @abstractmethod
    def validate(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        """Check complete content that came from an operation and return it normalized."""

    def record_path(self, part: Part, record: str | None) -> tuple[str, ...]:
        """Return where the fields of a record lie in the content."""
        if self.record is None and record:
            raise KernelError("invalid_request", f"{part.name} is one document. Name the field in the operation: "
                              f"{record}.<field>=<value>.", part=part.name)
        if self.record is not None and not record:
            raise KernelError("invalid_request", f"Name a {self.record}: {part.name}.<name>.", part=part.name)
        return (record,) if record else ()

    def prepare(self, part: Part, op: Op) -> Op:
        """Check a change by itself and return it normalized."""
        return op

    @abstractmethod
    def commit(self, state: StateService, part: Part, update: Update) -> dict[str, Any]:
        """Check the changed fields, write them and return what else to report.

        ``status`` and ``fields`` in the answer replace the usual ones, for example when the
        record is not there any more.
        """

    def overview(self, content: dict[str, Any]) -> Sequence[Listed]:
        """Return the records for the entry of the instance, in the order of the list."""
        return ()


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


def find_part(instance: Instance, item: str) -> tuple[Part, str]:
    """Resolve ``part[.rest]`` and return the part and the rest, which may be empty."""
    name, _, rest = item.partition(".")
    return part_of(instance, name), rest
