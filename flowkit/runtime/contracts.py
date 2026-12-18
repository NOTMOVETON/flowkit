"""Values shared by the resolver, the command snapshot, and the journal."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, TypeAlias

from .errors import FlowError


Data: TypeAlias = 'dict[str, Data] | list[Data] | str | int | float | bool | None'


@dataclass(frozen=True)
class Owner:
    kind: Literal['package', 'instance']
    id: str
    path: str


@dataclass(frozen=True)
class Scope:
    project: str | None = None
    instance: str | None = None
    session: str | None = None
    occurrence: Occurrence | None = None
    workspace: str | None = None
    route: tuple[str, ...] | None = None


@dataclass(frozen=True)
class Resource:
    value: Data
    owner: Owner
    address: str
    origin: str
    snapshot_path: str
    digest: str
    raw: bytes
    requested: str | None = None
    resource: str | None = None

    def source(self) -> dict[str, Data]:
        source = {
            'address': self.address,
            'requested': self.requested if self.requested is not None else self.address,
            'owner': self.owner.kind,
            'id': self.owner.id,
            'path': self.owner.path,
            'origin': self.origin,
            'snapshot_path': self.snapshot_path,
            'digest': self.digest,
        }
        if self.resource is not None:
            source['resource'] = self.resource
        return source


@dataclass(frozen=True)
class Occurrence:
    path: str
    instance: str | None
    definition: Resource
    parent: Occurrence | None = None
    bindings: tuple[dict[str, Data], ...] = ()
    wrapper: Resource | None = None
    # The registered table is carried only while following package-local paths from the project root.
    occurrences: Resource | None = None

    def selection(self, project: str) -> dict[str, Data]:
        definition = self.path.rsplit('.', 1)[-1].split('::')[-1]
        if self.bindings:
            binding = self.bindings[-1]
            definition = binding.get('target_definition', binding.get('definition'))
        return {
            'project': project,
            'occurrence': self.path,
            'owner': self.instance,
            'package': self.definition.owner.id,
            'definition': definition,
            'bindings': list(self.bindings),
        }


@dataclass
class Rendered:
    text: str
    fragments: list[dict[str, Data]] = field(default_factory=list)
