"""Remember which project a session works in, for the separate processes that serve it.

A hook knows the working directory of a session but the MCP server often does not. The hook leaves
one small private file per session in the user's FlowKit data folder and the server reads it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import time
from typing import Callable

from flowkit.kernel import api

from .sessions import SessionInfo, host_session, with_plugin_version

_KEEP_SECONDS = 30 * 24 * 3600


@dataclass(frozen=True)
class Binding:
    """The project, starting folder and identity the host gave for one session."""

    root: Path
    cwd: str | None = None
    session_info: SessionInfo = field(default_factory=dict)


class Bindings:
    """The binding files of one user."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def _file(self, key: str) -> Path:
        return self._folder / f"{sha256(key.encode('utf-8')).hexdigest()[:40]}.json"

    def find(self, key: str) -> Binding | None:
        """Return the binding of a session while its project still exists."""
        try:
            data = json.loads(self._file(key).read_text(encoding="utf-8"))
            if data["session"] != key:
                return None
            root = Path(data["project"])
            raw = data.get("session_info")
            info: SessionInfo = {}
            if isinstance(raw, dict):
                info = host_session(raw.get("host"), raw.get("id"), raw.get("transcript_path"))
                info = with_plugin_version(info, raw.get("plugin_version"))
            return Binding(root, data.get("cwd"), info) if api.discover(root) == root else None
        except (OSError, ValueError, KeyError, TypeError, api.KernelError):
            return None

    def save(self, key: str, binding: Binding) -> None:
        """Bind a session. Without a writable folder the session only has to name its project itself."""
        data = {"session": key, "project": str(binding.root), "cwd": binding.cwd, "session_info": binding.session_info}
        try:
            self._folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            self._forget_old()
            descriptor, name = tempfile.mkstemp(dir=self._folder, prefix=".new-")
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                json.dump(data, stream)
            os.replace(name, self._file(key))
        except OSError:
            pass

    def turn(self, key: str) -> Callable[[], None]:
        """Wait until no other process is telling this session something; return what ends the turn.

        Several watched files may change at once, and each starts a process. Without turns two of them would
        tell the same before either is confirmed. A process that ends gives its turn up by itself.
        """
        try:
            self._folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            place = os.open(self._file(key).with_suffix(".turn"), os.O_CREAT | os.O_RDWR, 0o600)
        except OSError:
            return lambda: None
        os.utime(place)
        fcntl.flock(place, fcntl.LOCK_EX)
        return lambda: os.close(place)

    def _forget_old(self) -> None:
        limit = time.time() - _KEEP_SECONDS
        for file in self._folder.iterdir():
            try:
                if file.stat().st_mtime < limit:
                    file.unlink()
            except FileNotFoundError:
                continue  # Another process was faster.
