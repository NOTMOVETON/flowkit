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
    """Start a background shell command without a terminal and yield its process."""
    process = subprocess.Popen([sys.executable, "-m", "flowkit.adapters.cli", "--root", str(lab.root),
                                "run", "a", "stay"], env={**os.environ, "PYTHONPATH": str(REPOSITORY)},
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    try:
        until = time.monotonic() + 60
        while not (lab.root / "a/ready").exists():
            assert time.monotonic() < until and process.poll() is None
            time.sleep(0.05)
        yield process
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=30)


@pytest.fixture
def agent(lab):
    """Run a command as an agent."""
    return lambda command, **args: api.dispatch(command, args, session="agent", root=lab.root)
