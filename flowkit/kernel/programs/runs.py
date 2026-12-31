"""Which programs of the project run on this machine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess

from ..io.store import Area, Store

_BOOT = Path("/proc/sys/kernel/random/boot_id")
_TABLES = Area("programs", ((
    """CREATE TABLE program_runs (
        instance TEXT NOT NULL, program TEXT NOT NULL, process INTEGER NOT NULL, identity TEXT NOT NULL,
        since TEXT NOT NULL, PRIMARY KEY(instance, program, process)) WITHOUT ROWID""",
),))


@dataclass(frozen=True)
class Run:
    """One program that runs: its process and the time it was started, in UTC."""

    process: int
    since: str


class Runs:
    """Records of started programs. Instances are told apart by their folder.

    A record counts only while the very process it names is alive, so one that was left behind is ignored.
    """

    def __init__(self, store: Store) -> None:
        self._store = store

    def add(self, instance: str, program: str, process: int) -> None:
        """Note that a program has just been started. Records of ended ones go away."""
        with self._store.transaction(_TABLES) as db:
            for row in db.execute("SELECT process, identity FROM program_runs").fetchall():
                if _identity(row["process"]) != row["identity"]:
                    db.execute("DELETE FROM program_runs WHERE process = ?", (row["process"],))
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            db.execute("INSERT OR REPLACE INTO program_runs VALUES (?, ?, ?, ?, ?)",
                       (instance, program, process, _identity(process), now))

    def remove(self, instance: str, program: str, process: int) -> None:
        """Note that a program has ended."""
        with self._store.transaction(_TABLES) as db:
            db.execute("DELETE FROM program_runs WHERE instance = ? AND program = ? AND process = ?",
                       (instance, program, process))

    def alive(self, instance: str, program: str) -> list[Run]:
        """Return the runs of a program that go on, oldest first."""
        with self._store.transaction(_TABLES, write=False) as db:
            rows = db.execute("SELECT process, identity, since FROM program_runs WHERE instance = ? AND program = ? "
                              "ORDER BY since, process", (instance, program)).fetchall()
        return [Run(row["process"], row["since"]) for row in rows
                if row["identity"] and _identity(row["process"]) == row["identity"]]


def _identity(process: int) -> str:
    """Tell a process from any other that has its number at another time; empty when there is none."""
    try:
        status = Path(f"/proc/{process}/stat").read_text(encoding="utf-8", errors="replace")
        # The name of the program comes second, in brackets, and may hold anything.
        state, *numbers = status.rpartition(")")[2].split()
        return "" if state in "ZX" else f"{_BOOT.read_text(encoding='ascii').strip()}:{numbers[18]}"
    except OSError:
        pass
    if os.path.isdir("/proc/self"):
        return ""
    # Systems without /proc, such as macOS.
    shown = subprocess.run(["ps", "-o", "lstart=", "-p", str(process)], capture_output=True, text=True, check=False)
    return shown.stdout.strip()
