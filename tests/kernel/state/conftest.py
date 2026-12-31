"""A project whose instances keep works, records and a document."""

from __future__ import annotations

import pytest
from kernel_state import CONTRACTS, STATE, Lab


@pytest.fixture
def lab(project, make_extension) -> Lab:
    project.ok("install", source=str(make_extension(state=STATE, files=CONTRACTS)))
    project.ok("connect", extension="sample", folder="a")
    project.ok("connect", extension="sample", folder="b")
    return Lab(project)
