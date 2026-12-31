"""The project ``lab`` with a designing and a researching instance."""

from __future__ import annotations

import pytest
from kernel_work import CODE, DESIGN, DESIGN_FILES, PROJECT, RESEARCH, STUDY, STUDY_FILES, Lab, write_method


@pytest.fixture
def lab(tmp_path) -> Lab:
    workspace = Lab(tmp_path / "project")
    workspace.ok("person", "init")
    for manifest, files in ((DESIGN, DESIGN_FILES), (STUDY, STUDY_FILES)):
        workspace.ok("person", "install", source=str(write_method(tmp_path / manifest["id"], manifest, files)))
    workspace.write("flowkit.yaml", PROJECT)
    (workspace.root / "src").mkdir()
    workspace.instance("code", CODE)
    workspace.instance("code/tools", "extension: design\n")
    workspace.instance("research", RESEARCH)
    return workspace
