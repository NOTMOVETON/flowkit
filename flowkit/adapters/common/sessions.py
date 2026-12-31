"""The rules of session keys: one stable key for every agent of every host."""

from __future__ import annotations

# The argument of every MCP tool that carries the key when the host does not attach one itself.
SESSION_ARGUMENT = "_session"
_MAX_LENGTH = 256


def valid_key(value: object) -> bool:
    """Tell whether the kernel accepts a value as a session key."""
    return (isinstance(value, str) and 1 <= len(value) <= _MAX_LENGTH and value.isprintable()
            and not any(char.isspace() for char in value))


def agent_key(host: str, *identifiers: object) -> str | None:
    """Join the host name and the ids a host gives an agent, or return ``None`` when one is unusable.

    The host name keeps equal ids of different hosts apart when they share a project.
    """
    key = ":".join((host, *(item if valid_key(item) else " " for item in identifiers)))  # type: ignore[arg-type]
    return key if valid_key(key) else None
