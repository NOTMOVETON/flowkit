"""Two methods in the new formats: ``demo`` discusses designs, ``study`` checks facts."""

from __future__ import annotations

import pytest
from kernel_contexts import DEMO, DEMO_FILES, STUDY, STUDY_FILES, ContextWorkspace, write_method


@pytest.fixture
def make_method(tmp_path):
    """Write and return the folder of an extension given by a manifest and its files."""
    def make(manifest, files=None):
        return write_method(tmp_path / f"{manifest['id']}-src", manifest, files or {})
    return make


@pytest.fixture
def bare(tmp_path) -> ContextWorkspace:
    """An approved empty project."""
    workspace = ContextWorkspace(tmp_path / "project")
    workspace.ok("init")
    return workspace


@pytest.fixture
def lab(bare, make_method) -> ContextWorkspace:
    """A project with ``code`` and ``code.tools`` of demo and ``research`` of study."""
    bare.ok("install", source=str(make_method(DEMO, DEMO_FILES)))
    bare.ok("install", source=str(make_method(STUDY, STUDY_FILES)))
    bare.write("flowkit.yaml", """\
format: 2
description: The example project publishes a format.
instructions: Keep the example reproducible.
extensions: {demo: {version: 1.0.0}, study: {version: 1.0.0}}
instances: [code, code/tools, research]
""")
    bare.write("src/AGENTS.md", "Treat this checkout as read-only.\n")
    bare.instance("code", """\
description: Current design work
project: {code: ../src, rules: ../src/AGENTS.md}
rules: Record decisions in the lab documentation.
skills:
  architecture: {use: {research: research.investigate}}
""")
    bare.instance("code/tools", "description: Independent experiments\n")
    bare.instance("research", "description: Shared evidence\n", extension="study")
    return bare
