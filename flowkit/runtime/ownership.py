"""Compare physical write claims in the registered workspace."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .errors import FlowError


def overlaps(path: Path, other: Path) -> bool:
    return path.is_relative_to(other) or other.is_relative_to(path)


@dataclass(frozen=True)
class WriteClaim:
    instance: str
    resource: str
    path: Path
    directory: bool = False
    state_type: str | None = None

    def contains_own_dynamic_state(self, other: WriteClaim) -> bool:
        return (self.directory and not other.directory and self.instance == other.instance
                and self.state_type == other.state_type and self.path in other.path.parents)

    def check(self, other: WriteClaim) -> None:
        if not overlaps(self.path, other.path):
            return
        if self.contains_own_dynamic_state(other) or other.contains_own_dynamic_state(self):
            return
        raise FlowError('resource_overlap',
                        f'{self.instance}/{self.resource} overlaps {other.instance}/{other.resource}: {self.path}',
                        instance=self.instance, resource=self.resource, path=str(self.path),
                        other_instance=other.instance, other=other.resource, other_path=str(other.path))
