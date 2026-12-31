"""Show how far a long command is, on one line of the terminal that is written over again and again."""

from __future__ import annotations

import sys


def show_progress(done: int, total: int, seconds: float | None) -> None:
    """Write the state of the work; the last call ends the line."""
    left = "" if seconds is None or done == total else f", about {_time(seconds)} left"
    print(f"\r\x1b[K{done} of {total} parts of notes{left}. Ctrl+C stops it; the next run goes on from there.",
          end="\n" if done == total else "", file=sys.stderr, flush=True)


def _time(seconds: float) -> str:
    return f"{round(seconds / 60)} min" if seconds >= 90 else f"{max(1, round(seconds))} s"
