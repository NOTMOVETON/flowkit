"""Shared values for one resolved project, independent of the client transport."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


class EngineError(Exception):
    """A recoverable error safe to report through an engine client."""

    def __init__(self, code: str, message: str, **details: object) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "details": self.details}


@dataclass(frozen=True)
class Package:
    ref: str
    root: Path
    manifest: dict
    digest: str


@dataclass(frozen=True)
class Instance:
    address: str
    package: Package
    config: dict
    space: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Project:
    root: Path
    config: dict
    instances: dict[str, Instance]
    spaces: dict[str, dict] = field(default_factory=dict)
