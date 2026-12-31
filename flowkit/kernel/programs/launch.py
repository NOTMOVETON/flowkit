"""Run a program in the foreground of the terminal or the service that started it."""

from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
from types import FrameType
from typing import Any, Callable, Iterator, Mapping, Sequence

from ..errors import KernelError
from ..extensions.programs import command_words, effective_settings
from ..io.files import task_lock
from ..project.tree import Instance, Project
from ..schema import json_text
from ..secrets.api import Delivery
from .runs import Runs

_SECRET = "FLOWKIT_SECRET_"
_PROGRAM = "flowkit"


def program_session(instance: Instance, program: str) -> str:
    """Return the session key under which a program works in the project."""
    return f"program:{instance.address}.{program}"


def flowkit_path(environment: Mapping[str, str]) -> str:
    """Return the full path of the ``flowkit`` program: the one of this very installation if it has one."""
    beside = Path(sys.executable).parent / _PROGRAM
    for found in (environment.get("FLOWKIT_BIN"), str(beside), shutil.which(_PROGRAM, path=environment.get("PATH"))):
        if found and os.access(found, os.X_OK):
            return os.path.abspath(found)
    raise KernelError("program_failed", "The program flowkit was not found. Put it on PATH, or its full path into "
                      "FLOWKIT_BIN.")


def program_environment(project: Project, instance: Instance, program: str, secrets: Delivery,
                        outer: Mapping[str, str]) -> dict[str, str]:
    """Return the variables of a program: those of the person who starts it, and what an operation is told."""
    settings = effective_settings(instance.extension, project.core, instance.config.settings)
    kept = {name: value for name, value in outer.items() if not name.startswith(_SECRET)}
    return {**kept, **secrets.environment, "FLOWKIT_PROJECT_ROOT": str(project.root),
            "FLOWKIT_INSTANCE": instance.address, "FLOWKIT_INSTANCE_FOLDER": str(instance.folder),
            "FLOWKIT_EXTENSION_FOLDER": str(instance.extension.root), "FLOWKIT_SETTINGS": json_text(settings),
            "FLOWKIT_BIN": flowkit_path(outer), "FLOWKIT_SESSION": program_session(instance, program)}


def _start(instance: Instance, program: str, words: Sequence[str], environment: Mapping[str, str]) -> subprocess.Popen:
    """Start a program in the folder of its instance, with the terminal of this process."""
    command = [*command_words(instance.extension, program), *words]
    try:
        return subprocess.Popen(command, cwd=instance.folder, env=dict(environment))
    except OSError as exc:
        raise KernelError("program_failed", f"The program {program} could not be started: {command[0]}: "
                          f"{exc.strerror}.", program=program, command=command) from exc


def _finish(process: subprocess.Popen) -> int:
    """Wait for a program and return its exit code as a shell shows it: 128 and the number of a signal."""
    code = process.wait()
    return code if code >= 0 else 128 - code


@contextmanager
def _passing_signals(target: Callable[[], subprocess.Popen | None]) -> Iterator[None]:
    """Hand signals on to the program instead of ending before it.

    What is typed in a terminal, such as Ctrl-C, reaches the program from there, so it is not sent twice.
    """
    def pass_on(number: int, frame: FrameType | None) -> Any:
        process = target()
        if process is None:
            raise KeyboardInterrupt
        if process.poll() is None and not (number in typed and sys.stdin.isatty()):
            process.send_signal(number)

    typed = {signal.SIGINT, signal.SIGQUIT}
    before = {number: signal.signal(number, pass_on) for number in (*typed, signal.SIGTERM, signal.SIGHUP)}
    try:
        yield
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)


def run_program(project: Project, runs: Runs, instance: Instance, program: str, words: Sequence[str],
                environment: Mapping[str, str]) -> int:
    """Run a program until it ends and return its exit code. ``words`` are added to its command line."""
    process: subprocess.Popen | None = None
    with _passing_signals(lambda: process):
        with task_lock(project.root, "program", instance.path, program):
            running = runs.alive(instance.path, program)
            if running and not instance.extension.programs[program]["several"]:
                raise KernelError("program_running", f"{program} of {instance.address} already runs since "
                                  f"{running[0].since} as process {running[0].process}. Stop that one first.",
                                  program=program, instance=instance.address, process=running[0].process)
            process = _start(instance, program, words, environment)
            try:
                runs.add(instance.path, program, process.pid)
            except BaseException:
                process.kill()
                process.wait()
                raise
        try:
            return _finish(process)
        finally:
            runs.remove(instance.path, program, process.pid)
