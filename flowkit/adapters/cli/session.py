"""Choose the session key of a command when nobody gave one."""

from __future__ import annotations

import os
from pathlib import Path

from .. import hosts

RULE = ("Without a key, the shell of a Claude Code session uses the key of that session, as its tools do. Elsewhere "
        "the commands of one terminal window share one, and all commands without a terminal share another one per "
        "user and project.")


def default_key() -> str:
    """Return the key of the agent session the command runs in, else of its terminal, else the shared one.

    An agent environment may name its session in the variables of its shell. The first process of the
    terminal session, normally its shell, tells windows apart. Its start time is part of the key because
    process ids are used again.
    """
    for host in hosts.HOSTS.values():
        key = host.process_key(os.environ)
        if key:
            return key
    if not _has_terminal():
        return f"user:{os.getuid()}"
    leader = os.getsid(0)
    started = _start_time(leader)
    return f"terminal:{leader}-{started}" if started else f"terminal:{leader}"


def is_shared(key: str | None) -> bool:
    """Tell whether unrelated conversations may use this key as well."""
    return key == f"user:{os.getuid()}"


def _has_terminal() -> bool:
    """Tell whether there is a controlling terminal, wherever input and output of the command go."""
    try:
        os.close(os.open("/dev/tty", os.O_RDONLY | os.O_NOCTTY))
    except OSError:
        return False
    return True


def _start_time(process: int) -> str:
    """Return when a process started, in ticks since the system did; empty where that is unknown."""
    try:
        stat = Path(f"/proc/{process}/stat").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    # The name of the program comes second, in brackets, and may hold anything.
    return stat.rpartition(")")[2].split()[19]
