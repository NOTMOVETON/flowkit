"""The rules of session keys: one stable key for every agent of every host."""

from __future__ import annotations

from pathlib import Path
from typing import TypedDict

# The argument of every MCP tool that carries the key when the host does not attach one itself.
SESSION_ARGUMENT = "_session"
PLUGIN_VERSION_ENV = "FLOWKIT_PLUGIN_VERSION"
_MAX_LENGTH = 256


class SessionInfo(TypedDict, total=False):
    """Details of a session that a wrapper can supply to feedback."""

    host: str
    id: str
    transcript_path: str
    plugin_version: str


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


def host_session(host: object, identifier: object, transcript: object = None) -> SessionInfo:
    """Describe the real host and id. Check the pointer without opening or resolving it."""
    info: SessionInfo = {}
    if isinstance(host, str) and valid_key(host):
        info["host"] = host
    if isinstance(identifier, str) and valid_key(identifier):
        info["id"] = identifier
    if "host" in info and "id" in info and isinstance(transcript, str) and transcript.isprintable():
        path = Path(transcript)
        if path.is_absolute() and not {".secrets", ".."}.intersection(path.parts):
            info["transcript_path"] = transcript
    return info


def with_plugin_version(info: SessionInfo, version: object) -> SessionInfo:
    """Keep the supplied plugin version when usable, or keep the version already known."""
    if isinstance(version, str) and valid_key(version):
        return {**info, "plugin_version": version}
    return info
