"""Ask the person at the terminal before a command allows or changes something for them."""

from __future__ import annotations

import getpass
import sys
from typing import TextIO
import warnings

from flowkit.kernel import api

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


def entered(prompt: str) -> str:
    """Read one line from the controlling terminal without showing what is typed."""
    try:
        with warnings.catch_warnings():
            # Python would go on and show the text when it cannot switch the echo off.
            warnings.simplefilter("error", getpass.GetPassWarning)
            return getpass.getpass(prompt)
    except (OSError, EOFError, UnicodeError, getpass.GetPassWarning) as exc:
        raise api.KernelError("human_required", "This terminal cannot take a value without showing it. Nothing was "
                              "stored; use --from-file.") from exc


def open_terminal(mode: str) -> TextIO:
    """Open the terminal that controls this process, wherever its input and output go."""
    return open(_TERMINAL, mode, encoding="utf-8", errors="replace")
