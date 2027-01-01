"""Write an event down and find out which sessions it concerns."""

from __future__ import annotations

from typing import TYPE_CHECKING, Collection, Iterable, Iterator, Mapping

from ..errors import KernelError
from ..project.tree import Instance, Project
from ..state.api import StateService, part_of
from ..storage.api import parse_ref
from .changelog import ChangeLog, Event
from .following import Binding, Following
from .signals import forget_signals, signal

if TYPE_CHECKING:
    from ..api import Kernel

# The notes that each carried work names as its materials, by instance folder and work; a note is given by the
# folder of its instance and its id.
Materials = Mapping[tuple[str, str], frozenset[tuple[str, str]]]


def attend(kernel: Kernel, session: str) -> None:
    """Note that a session is there, and forget what sessions that are long gone were bound to."""
    gone = ChangeLog(kernel.database).begin(session)
    if gone:
        Following(kernel.database).forget(gone)
        forget_signals(kernel.root, gone)


def materials_of(state: StateService, bindings: Iterable[Binding]) -> Materials:
    """Read the materials of the works that are carried now."""
    instances = {item.path: item for item in state.storage.project.instances.values()}
    return {(item.instance, item.target): frozenset(_notes(state, instances[item.instance], item.target))
            for item in bindings if item.kind == "work" and item.until is None and item.instance in instances}


def _notes(state: StateService, instance: Instance, work: str) -> Iterator[tuple[str, str]]:
    part, _, name = work.partition(".")
    try:
        record = state.read(part_of(instance, part)).get(name, {})
    except KernelError:
        return  # A state file that is damaged now has no materials to offer.
    yield from material_notes(state.storage.project, instance, record.get("materials", ()))


def material_notes(project: Project, instance: Instance, references: Iterable[str]) -> Iterator[tuple[str, str]]:
    """Name materials visible from a work by instance folder and note id."""
    for reference in map(parse_ref, references):
        owner = project.instances.get(reference.address) if reference.address else instance
        if owner is not None and project.visible(instance, owner.extension.id):
            yield owner.path, reference.id


def carried_materials(kernel: Kernel) -> Materials:
    """Return the materials of all carried works; reads the state only when there are any."""
    carried = Following(kernel.database).carried()
    return materials_of(kernel.open_state(kernel.open_storage()), carried) if carried else {}


def concerns(binding: Binding, event: Event, materials: Materials) -> bool:
    """Tell whether an event is what a session is bound to."""
    if binding.kind == "work":
        if event.kind == "work":
            return (event.instance, event.name) == (binding.instance, binding.target)
        return event.kind == "note" and event.note_key in materials.get((binding.instance, binding.target), ())
    if not event.ruled:
        return False
    if binding.kind == "follow":
        return event.instance == binding.instance
    return event.kind == "note" and event.note_key == (binding.instance, binding.target)


def tell(kernel: Kernel, event: Event, materials: Materials, *,
         displaced: Collection[str] = (), takeover: str | None = None) -> int:
    """Write an event down, signal the sessions it concerns, and return its number."""
    seq = ChangeLog(kernel.database).add(event, displaced=displaced, takeover=takeover)
    following = Following(kernel.database)
    # A signal may wake a reader immediately, so record the event and its recipients first.
    # A work may name materials of another instance.
    bindings = [*following.of_instance(event.instance),
                *(item for item in (following.carried() if materials else ()) if item.instance != event.instance)]
    interested = {item.session for item in bindings
                  if item.session != event.author and item.covers(seq) and concerns(item, event, materials)}
    signal(kernel.root, interested.union(displaced))
    return seq
