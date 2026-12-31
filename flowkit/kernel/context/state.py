"""Show the state that instructions select with ``state_fields``."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Mapping

from ..project.tree import Instance
from ..state.api import StateService
from .document import fenced_value
from .parts import Part, render

if TYPE_CHECKING:
    from .providers import Providers


class PartTexts:
    """Turn parts into text for one answer, reading each state item only once."""

    def __init__(self, providers: Providers, state: StateService) -> None:
        self._providers = providers
        self._state = state
        self._items: dict[tuple[str, str], Any] = {}

    def text(self, part: Part, instance: Instance | None, values: Mapping[str, Any],
             schema: Mapping[str, Any]) -> str:
        """Fill the placeholders of a part, or show the state it selects as data.

        State parts that the instance switched off or does not have are left out.
        """
        if not part.state_fields:
            return render(part, values, schema)
        if instance is None:
            return ""
        declared = instance.extension.manifest["state"]
        items = [item for item in part.state_fields
                 if (name := item.partition(".")[0]) in declared and instance.config.state.get(name, True)]
        if not items:
            return ""
        return fenced_value({"instance": instance.address,
                             "state": {item: self._read(instance, item) for item in items}})

    def _read(self, instance: Instance, item: str) -> Any:
        key = (instance.address, item)
        if key not in self._items:
            self._items[key] = self._providers.state(self._state, instance, item)
        return self._items[key]
