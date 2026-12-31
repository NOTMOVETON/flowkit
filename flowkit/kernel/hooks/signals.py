"""One small file per session that changes whenever there is news for it or it is bound to something else.

A host that watches files wakes the session by it, even when the change itself touched no file the session
watches, or when that came before the report was complete.
"""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import time
from typing import Iterable

from ..io.files import write_text

_FOLDER = ".flowkit/signals"


def _relative(session: str) -> str:
    return f"{_FOLDER}/{sha256(session.encode('utf-8')).hexdigest()[:32]}"


def signal_file(root: Path, session: str) -> Path:
    """Return the file of a session. It is made if there is none, because only a file can be watched."""
    path = root / _relative(session)
    if not path.is_file():
        signal(root, [session])
    return path


def signal(root: Path, sessions: Iterable[str]) -> None:
    """Change the files of sessions."""
    for session in set(sessions):
        write_text(root, _relative(session), f"{time.time_ns()}\n")


def forget_signals(root: Path, sessions: Iterable[str]) -> None:
    """Remove the files of sessions that are gone."""
    for session in sessions:
        (root / _relative(session)).unlink(missing_ok=True)
