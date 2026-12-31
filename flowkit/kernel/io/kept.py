"""Costly objects that a long-lived process keeps between commands."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass, field
from threading import Lock, Timer
from time import monotonic
from typing import Any, Callable, Hashable, TypeVar

Item = TypeVar("Item")


@dataclass
class _Item:
    used: float = 0.0
    value: Any = None
    made: bool = False
    lock: Lock = field(default_factory=Lock)


class Kept:
    """What one process has made once and uses again, such as a loaded model.

    Whoever runs several commands in a process owns one and passes it to every ``dispatch``. Without it a
    command keeps things only for itself. An object nobody asked for during ``idle_seconds`` is let go;
    a command that still holds it is not disturbed.
    """

    def __init__(self, idle_seconds: float | None = None, *, clock: Callable[[], float] = monotonic) -> None:
        self._idle_seconds = idle_seconds
        self._clock = clock
        self._items: dict[Hashable, _Item] = {}
        self._lock = Lock()
        self._timer: Timer | None = None

    def get(self, key: Hashable, make: Callable[[], Item]) -> Item:
        """Return the object under a key; the first call makes it while others that ask for the same wait."""
        with self._lock:
            item = self._items.setdefault(key, _Item())
            item.used = self._clock()
            self._watch()
        with item.lock:
            if not item.made:
                item.value, item.made = make(), True
                item.used = self._clock()
            return item.value

    def release_idle(self) -> int:
        """Let go of what was idle for too long and return how much is left."""
        with self._lock:
            if self._idle_seconds is not None:
                latest, before = self._clock() - self._idle_seconds, len(self._items)
                self._items = {key: item for key, item in self._items.items() if item.used > latest}
                if len(self._items) < before:
                    _return_memory()
            self._timer = None
            self._watch()
            return len(self._items)

    def _watch(self) -> None:
        """Look again when the first object may have become idle. Nothing runs while nothing is kept."""
        if self._idle_seconds is None or self._timer is not None or not self._items:
            return
        first = min(item.used for item in self._items.values())
        self._timer = Timer(max(0.0, first + self._idle_seconds - self._clock()), self.release_idle)
        self._timer.daemon = True
        self._timer.start()


def _return_memory() -> None:
    """Hand freed memory back to the system. The C library of Linux would keep hundreds of megabytes of a model."""
    try:
        ctypes.CDLL(None).malloc_trim(0)
    except (AttributeError, OSError, TypeError):
        pass  # Other systems have no such function.
