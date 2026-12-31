"""What a declared program runs and where it can be seen, once it belongs to an instance."""

from __future__ import annotations

import os
from typing import Any, Mapping

from ..errors import KernelError
from .contracts import declared_settings
from .model import Extension
from .templates import PLACEHOLDER

_SCRIPT = ".py"


def command_words(extension: Extension, program: str) -> list[str]:
    """Return the command line of a program with full paths for the files of the extension.

    A word with a slash or the ending of a Python file names such a file, unless it is an absolute path, an
    option or an address with a scheme. Any other word names one only when the extension has it.
    """
    return [_word(extension, word) for word in extension.programs[program]["run"]]


def _word(extension: Extension, word: str) -> str:
    if word.startswith(("-", "/")) or "://" in word:
        return word
    if "/" in word or word.endswith(_SCRIPT) or os.path.isfile(extension.root / word):
        return str(extension.file(word))
    return word


def effective_settings(extension: Extension, core: Extension, given: Mapping[str, Any]) -> dict[str, Any]:
    """Return every setting of an instance: its own value, else the default of the first skill that has it."""
    return {setting: given.get(setting, next(default for _, default in skills.values()))
            for setting, skills in declared_settings(extension, core).items()}


def program_url(extension: Extension, program: str, settings: Mapping[str, Any]) -> str | None:
    """Return where a program can be seen, with ``{{settings.<name>}}`` filled in, or nothing."""
    text = extension.programs[program].get("url")
    return None if text is None else PLACEHOLDER.sub(lambda match: str(settings[_setting(match[1])]), text)


def _setting(placeholder: str) -> str:
    return placeholder.partition(".")[2]


def check_program(extension: Extension, program: str, core: Extension) -> None:
    """Check that the files a program names exist and that its ``url`` uses only declared settings."""
    label = f"program {program}"
    try:
        command_words(extension, program)
    except KernelError as exc:
        raise KernelError(exc.code, f"{label} run: {exc.message} A word with a slash names a file of the extension.",
                          **exc.details) from exc
    known = declared_settings(extension, core)
    for match in PLACEHOLDER.finditer(extension.programs[program].get("url", "")):
        if match[1].partition(".")[0] != "settings" or _setting(match[1]) not in known:
            raise KernelError("invalid_template", f"The url of {label} uses {match[1]!r}. Use settings.<name> with a "
                              "setting that a skill declares.", field=f"{label} url", known=sorted(known))
