"""Keep a program running: what a service manager of a system has to offer."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import re
from typing import Any, Iterable, Mapping, Protocol

from ..errors import KernelError

_UNFIT = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class Service:
    """A program to keep running. ``command`` has a full path first; ``environment`` never holds a secret."""

    id: str
    description: str
    command: tuple[str, ...]
    environment: Mapping[str, str]


class ServiceManager(Protocol):
    """The service manager of a user. ``name`` is what a person knows it by."""

    name: str

    def available(self) -> bool:
        """Tell whether this machine has it and it answers."""

    def enable(self, service: Service) -> dict[str, Any]:
        """Start a service now and with every session of the user; return what to tell the person."""

    def disable(self, service: str) -> bool:
        """Stop a service, given by its id, and forget it; return whether there was one."""

    def enabled(self, service: str) -> bool:
        """Tell whether a service is known, without asking anything that may take long."""


def service_id(root: str, instance: str, program: str) -> str:
    """Name the service of a program of an instance, given by its folder, in a project."""
    readable = _UNFIT.sub("-", program.lower()).strip("-")
    return f"flowkit-{readable}-{sha256(chr(0).join((root, instance, program)).encode('utf-8')).hexdigest()[:12]}"


def choose(managers: Iterable[ServiceManager], otherwise: str) -> ServiceManager:
    """Return the first manager this machine has. ``otherwise`` is the command that works without one."""
    for manager in managers:
        if manager.available():
            return manager
    raise KernelError("service_unavailable", "This machine has no service manager that FlowKit can use. Start the "
                      f"program yourself: {otherwise}", command=otherwise)
