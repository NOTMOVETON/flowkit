"""Follow the links of maps from the notes that were found."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Collection, Hashable, Iterable, Mapping, Sequence, TypeVar

from ..storage.links import edges
from ..storage.service import Storage

Node = TypeVar("Node", bound=Hashable)
Note = tuple[str, str]


def notes_in(storage: Storage, addresses: Collection[str]) -> set[Note]:
    """Return address and id of every registered note in the given instances."""
    return {(address, entry.id) for address, content in storage.maps.all().items() if address in addresses
            for entry in content.files.values()}


def neighbours(storage: Storage, notes: Collection[Note]) -> dict[Note, list[Note]]:
    """Return which of the notes are linked, in both directions.

    A link pinned to an edition leads to the note as it is now, like any other.
    """
    linked: dict[Note, set[Note]] = defaultdict(set)
    for edge in edges(storage):
        source, target = (edge.address, edge.entry.id), (edge.ref.address or edge.address, edge.ref.id)
        if source != target and source in notes and target in notes:
            linked[source].add(target)
            linked[target].add(source)
    return {note: sorted(others) for note, others in linked.items()}


def expand(found: Iterable[Node], linked: Mapping[Node, Sequence[Node]], depth: int) -> dict[Node, tuple[Node, ...]]:
    """Return the notes within ``depth`` links of the found ones, each with the shortest way to it.

    The way starts at a found note and ends before the note itself, so its length is the distance.
    Of equally short ways the one from the better hit wins. The result is sorted by distance.
    """
    ways: dict[Node, tuple[Node, ...]] = {node: () for node in found}
    waiting = deque(ways)
    while waiting:
        node = waiting.popleft()
        if len(ways[node]) == depth:
            continue
        for other in linked.get(node, ()):
            if other not in ways:
                ways[other] = (*ways[node], node)
                waiting.append(other)
    return ways
