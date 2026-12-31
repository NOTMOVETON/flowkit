"""Parts of the kind ``document``: one YAML mapping checked by a contract."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..extensions.contracts import load_contract
from ..extensions.state_parts import PartForm
from ..schema import validate
from .parts import Kind, Part, Update

if TYPE_CHECKING:
    from .api import StateService


class DocumentKind(Kind):
    """One document whose fields are addressed by dotted paths. Its contract is checked when it changes."""

    form = PartForm(contract="schema")
    nested = True

    def validate(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        """Check the document against its contract."""
        validate(load_contract(part.instance.extension, part.declaration["schema"]).schema, content, label=part.name)
        return content

    def commit(self, state: StateService, part: Part, update: Update) -> dict[str, Any]:
        """Write the document."""
        state.write(part, self.validate(part, update.after))
        return {}
