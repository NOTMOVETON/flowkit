"""Parts of the kind ``records``: a mapping of names to fields checked by a contract."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..extensions.contracts import load_contract
from ..extensions.manifest import STATE_CONTRACTS
from ..fields import local_name
from ..schema import validate
from .ops import Op
from .parts import Part, Update

if TYPE_CHECKING:
    from .api import StateService


def _schema(part: Part) -> dict[str, Any]:
    return load_contract(part.instance.extension, part.declaration["fields"]).schema


class RecordsKind:
    """Independent records. Their contract comes from the extension."""

    contract = STATE_CONTRACTS["records"]
    nested = False

    def load(self, part: Part, data: dict[str, Any]) -> dict[str, Any]:
        """Require mappings; the contract is checked when a record changes."""
        for name, record in data.items():
            if not isinstance(record, dict):
                raise KernelError("invalid_value", f"The record {name} must be a mapping.", field=name)
        return data

    def dump(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        """Order the fields of every record as the contract does."""
        declared = list(_schema(part).get("properties", {}))
        return {name: {key: record[key] for key in dict.fromkeys((*declared, *record)) if key in record}
                for name, record in content.items()}

    def validate(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        """Check every record against the contract."""
        schema = _schema(part)
        for name, record in self.load(part, content).items():
            validate(schema, record, label=f"{part.name}.{name}")
        return content

    def record_path(self, part: Part, record: str | None) -> tuple[str, ...]:
        """Require the name of a record."""
        if not record:
            raise KernelError("invalid_request", f"Name a record: {part.name}.<name>.", part=part.name)
        return (record,)

    def prepare(self, part: Part, op: Op) -> Op:
        """Accept any field; the contract judges the complete record."""
        return op

    def commit(self, state: StateService, part: Part, update: Update) -> dict[str, Any]:
        """Write one record. A record without any field left is removed."""
        content = state.read(part)
        name = str(update.record)
        if update.before is None:
            local_name(name, "record name")
        if update.after:
            validate(_schema(part), update.after, label=f"{part.name}.{name}")
            state.write(part, {**content, name: update.after})
            return {}
        state.write(part, {key: record for key, record in content.items() if key != name})
        return {"status": "removed"}
