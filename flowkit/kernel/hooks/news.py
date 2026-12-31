"""Write an event down and find out which sessions it concerns."""

from __future__ import annotations

from typing import TYPE_CHECKING, Iterable, Iterator, Mapping

from ..errors import KernelError
from ..project.tree import Instance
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
    for reference in map(parse_ref, record.get("materials", ())):
        owner = state.storage.project.instances.get(reference.address) if reference.address else instance
        if owner is not None:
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
        return event.kind == "note" and (event.instance, event.name) in materials.get(
            (binding.instance, binding.target), ())
    if event.instance != binding.instance or not event.ruled:
        return False
    return binding.kind == "follow" or (event.kind == "note" and event.name == binding.target)


def tell(kernel: Kernel, event: Event, materials: Materials) -> int:
    """Write an event down, signal the sessions it concerns, and return its number."""
    seq, following = ChangeLog(kernel.database).add(event), Following(kernel.database)
    # A work may name materials of another instance.
    bindings = [*following.of_instance(event.instance),
                *(item for item in (following.carried() if materials else ()) if item.instance != event.instance)]
    signal(kernel.root, (item.session for item in bindings
                         if item.session != event.author and item.covers(seq) and concerns(item, event, materials)))
    return seq
