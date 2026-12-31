"""Parts of the kind ``document``: one YAML mapping checked by a contract."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..extensions.contracts import load_contract
from ..extensions.manifest import STATE_CONTRACTS
from ..schema import validate
from .ops import Op
from .parts import Part, Update

if TYPE_CHECKING:
    from .api import StateService


class DocumentKind:
    """One document whose fields are addressed by dotted paths."""

    contract = STATE_CONTRACTS["document"]
    nested = True

    def load(self, part: Part, data: dict[str, Any]) -> dict[str, Any]:
        """Take the document as it is; the contract is checked when it changes."""
        return data

    def dump(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        """Keep the order in which the fields were written."""
        return content

    def validate(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        """Check the document against its contract."""
        validate(load_contract(part.instance.extension, part.declaration["schema"]).schema, content, label=part.name)
        return content

    def record_path(self, part: Part, record: str | None) -> tuple[str, ...]:
        """A document has no records."""
        if record:
            raise KernelError("invalid_request", f"{part.name} is one document. Name the field in the operation: "
                              f"{record}.<field>=<value>.", part=part.name)
        return ()

    def prepare(self, part: Part, op: Op) -> Op:
        """Accept any field; the contract judges the complete document."""
        return op

    def commit(self, state: StateService, part: Part, update: Update) -> dict[str, Any]:
        """Write the document."""
        state.write(part, self.validate(part, update.after))
        return {}
