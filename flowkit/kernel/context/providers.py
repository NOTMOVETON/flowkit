"""The registry that lets every area contribute sections to an answer.

An area writes a provider and registers it on ``kernel.providers`` where the kernel is
composed. The context area itself is one of the providers (:mod:`flowkit.kernel.context.entry`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, Iterable, Literal

from ..errors import KernelError
from ..project.tree import Instance, Project
from ..state.api import StateService
from ..storage.api import StorageService
from .document import Document, TextOrigin
from .routing import Extensions, ResolvedSkill
from .sources import Sources
from .state import PartTexts

if TYPE_CHECKING:
    from ..api import Kernel


@dataclass(frozen=True)
class Section:
    """One part of an answer.

    ``slot`` names the part within its provider and scope. A session does not get the same text
    of a slot twice unless it asks for it. Sections of a skill are always given. ``shown`` is called
    only when the section is really given out, which a size limit may prevent. ``results`` are the numbers of
    kept results of change rules in the section; they are dropped once the answer is confirmed.
    ``origin`` marks a text to include in diagnostics. ``delivery_slot`` lets entries share a slot.
    """

    slot: str
    text: str
    shown: Callable[[], None] | None = None
    results: tuple[int, ...] = ()
    origin: TextOrigin | None = None
    delivery_slot: str = ""


@dataclass(frozen=True)
class Scope:
    """What is being opened, and the notes and the state it is about, for reading.

    ``instance`` is set for an instance and for a skill of an instance, ``skill`` and ``work``
    only for a skill. ``requested`` is false when the scope only precedes something else: a
    project then gives just what every reader needs, not its lists.
    """

    project: Project
    storage: StorageService
    state: StateService
    sources: Sources
    extensions: Extensions
    texts: PartTexts
    instance: Instance | None = None
    skill: ResolvedSkill | None = None
    work: str | None = None
    requested: bool = True

    @property
    def kind(self) -> Literal["project", "instance", "skill"]:
        """Which of the three entries this is."""
        return "skill" if self.skill else "instance" if self.instance else "project"


@dataclass(frozen=True)
class Opened:
    """What an answer of ``open`` was about. ``skill`` and ``work`` are absent for entries."""

    skill: ResolvedSkill | None = None
    work: str | None = None


def slot_name(scope: Scope, provider: str, slot: str) -> str:
    """Name a slot in the whole project: by the instance, the provider and the part."""
    return f"{scope.instance.address if scope.instance else ''}:{provider}:{slot}"


Provider = Callable[["Kernel", str, Scope], Iterable[Section]]
# Called with the session once an answer of ``open`` is complete and before it is given out. This is
# where an area may change state; an error of an observer refuses the answer.
OpenObserver = Callable[["Kernel", str, Opened], None]
StateReader = Callable[[StateService, Instance, str], Any]


@dataclass(frozen=True)
class _Registration:
    name: str
    provider: Provider
    order: int
    handles_work: bool


class Providers:
    """Section providers in order, and the reader of state parts used by ``state_fields``."""

    def __init__(self) -> None:
        self._registrations: list[_Registration] = []
        self._state_reader: StateReader | None = None

    @property
    def handles_work(self) -> bool:
        """Tell whether some provider understands ``open ... --work``."""
        return any(item.handles_work for item in self._registrations)

    def register(self, name: str, provider: Provider, *, order: int, handles_work: bool = False) -> None:
        """Add a provider. Sections appear by ascending ``order``; the context area has 100."""
        if any(item.name == name for item in self._registrations):
            raise ValueError(f"Two section providers are named {name}.")
        self._registrations.append(_Registration(name, provider, order, handles_work))
        self._registrations.sort(key=lambda item: item.order)

    def register_state_reader(self, reader: StateReader) -> None:
        """Set the function that returns ``<part>`` or ``<part>.<field>`` of an instance's state."""
        self._state_reader = reader

    def state(self, state: StateService, instance: Instance, item: str) -> Any:
        """Read one item named by ``state_fields``."""
        if self._state_reader is None:
            raise KernelError("not_implemented", "Instructions that show state are not available yet.",
                              address=instance.address, state=item)
        return self._state_reader(state, instance, item)

    def add_to(self, document: Document, kernel: Kernel, session: str, scope: Scope) -> None:
        """Append the sections of every provider to an answer."""
        for item in self._registrations:
            for section in item.provider(kernel, session, scope):
                name = slot_name(scope, item.name, section.slot)
                slot = section.delivery_slot or name
                document.add(name, section.text, slot="" if scope.skill else slot,
                             repeat=scope.requested and not section.delivery_slot,
                             shown=section.shown, results=section.results, origin=section.origin)
