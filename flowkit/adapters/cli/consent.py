"""Ask the person at the terminal before a command allows or changes something for them."""

from __future__ import annotations

import sys
from typing import TextIO

_TERMINAL = "/dev/tty"
_ANSWER = "yes"


def at_terminal() -> bool:
    """Tell whether a person types the command and reads its answer, and can be asked."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return False
    try:
        with open_terminal("w"):
            return True
    except OSError:
        return False


def agreed(text: str) -> bool:
    """Show a text and read the answer, both on the controlling terminal, so that no pipe can answer."""
    try:
        with open_terminal("w") as screen:
            screen.write(f"{text}\n\nType {_ANSWER} to go on: ")
        with open_terminal("r") as keyboard:
            return keyboard.readline().strip() == _ANSWER
    except (OSError, KeyboardInterrupt):
        return False


def open_terminal(mode: str) -> TextIO:
    """Open the terminal that controls this process, wherever its input and output go."""
    return open(_TERMINAL, mode, encoding="utf-8", errors="replace")
