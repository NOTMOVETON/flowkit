"""A project with an instance of an extension that has programs."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest
from kernel_programs import FILES, PROGRAMS, SKILLS

from flowkit.kernel import api

REPOSITORY = Path(__file__).resolve().parents[3]


@pytest.fixture
def lab(project, make_extension):
    project.ok("install", source=str(make_extension(files=FILES, programs=PROGRAMS, skills=SKILLS, operations=None)))
    project.ok("connect", extension="sample", folder="a")
    return project


@pytest.fixture
def seen(lab):
    """What the program ``show`` was given."""
    return lambda: json.loads(lab.read("a/seen.json"))


@pytest.fixture
def staying(lab):
    """The program ``stay``, started by a command of its own as if by a person; yields that process."""
    code = ("import sys\nfrom flowkit.kernel import api\n"
            f"done = api.dispatch('run', {{'instance': 'a', 'program': 'stay'}}, human=True, root={str(lab.root)!r})\n"
            "sys.exit(done.get('exit_code', 99))\n")
    process = subprocess.Popen([sys.executable, "-c", code], env={**os.environ, "PYTHONPATH": str(REPOSITORY)},
                               stdin=subprocess.DEVNULL)
    until = time.monotonic() + 60
    while not (lab.root / "a/ready").exists():
        assert time.monotonic() < until and process.poll() is None
        time.sleep(0.05)
    yield process
    if process.poll() is None:
        process.terminate()
    process.wait(timeout=30)


@pytest.fixture
def systemctl(tmp_path, monkeypatch):
    """A ``systemctl`` that writes down its calls. Set ``fails`` to words it must refuse."""
    folder, log, fails = tmp_path / "bin", tmp_path / "systemctl.log", tmp_path / "systemctl.fails"
    folder.mkdir()
    program = folder / "systemctl"
    program.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n'
                       f'if [ -f "{fails}" ] && grep -qxF -- "$2" "{fails}"; then echo "no bus" >&2; exit 1; fi\n')
    program.chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")

    class Fake:
        units = tmp_path / "user-home/.config/systemd/user"

        def calls(self) -> list[str]:
            return log.read_text().splitlines() if log.exists() else []

        def refuse(self, word: str) -> None:
            fails.write_text(word + "\n")
    return Fake()


@pytest.fixture
def agent(lab):
    """Run a command as an agent."""
    return lambda command, **args: api.dispatch(command, args, session="agent", root=lab.root)
