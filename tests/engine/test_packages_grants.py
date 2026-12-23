from dataclasses import replace
import os
import shutil

import pytest

from flowkit.engine.model import EngineError, Instance, Project
from flowkit.engine.packages.distribution import install_package, load_package
from flowkit.engine.packages.grants import (
    allow_external,
    read_project,
    require_trust,
    revoke_package,
    trust_package,
)


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "user-config"))
    root = tmp_path / "project"
    root.mkdir()
    root.joinpath("flowkit.yaml").write_text("format: 1\n", encoding="utf-8")
    source = tmp_path / "source"
    source.mkdir()
    source.joinpath("extension.yaml").write_text(
        """format: 1
id: practice
version: 1.0.0
process: study
skills:
  inspect:
    description: Inspect the material.
    instructions: {text: Inspect it.}
    inputs:
      schema: {type: object, additionalProperties: false}
    outputs:
      schema: {type: object, additionalProperties: false}
""",
        encoding="utf-8",
    )
    install_package(root, source)
    package = load_package(root, "practice@1.0.0")
    return Project(root, {}, {"study": Instance("study", package, {"project": {}})})


def test_trust_matches_exact_package_and_project(project, tmp_path):
    package = project.instances["study"].package
    with pytest.raises(EngineError, match="requires approval"):
        require_trust(project.root, package)
    with pytest.raises(EngineError, match="digest"):
        trust_package(project.root, package.ref, "incorrect")
    assert trust_package(project.root, package.ref, package.digest) == {
        "ref": package.ref, "digest": package.digest, "trusted": True,
    }
    require_trust(project.root, package)
    with pytest.raises(EngineError):
        require_trust(project.root, replace(package, root=tmp_path / "source"))
    with pytest.raises(EngineError):
        require_trust(project.root, replace(package, manifest={}))

    new_root = tmp_path / "copied"
    shutil.copytree(project.root, new_root)
    copied_package = load_package(new_root, package.ref)
    assert copied_package.digest == package.digest
    with pytest.raises(EngineError, match="requires approval"):
        require_trust(new_root, copied_package)

    assert revoke_package(project.root, package.ref)["trusted"] is False
    assert revoke_package(project.root, package.ref)["trusted"] is False
    assert load_package(project.root, package.ref) == package
    with pytest.raises(EngineError, match="requires approval"):
        require_trust(project.root, package)


def test_replacing_the_project_directory_invalidates_grants(project, tmp_path):
    package = project.instances["study"].package
    directory = tmp_path / "external"
    directory.mkdir()
    file = directory / "AGENTS.md"
    file.write_text("An external instruction")
    project.instances["study"].config["project"]["instructions"] = str(file)
    trust_package(project.root, package.ref, package.digest)
    allow_external(project.root, directory)
    moved = project.root.rename(tmp_path / "previous")
    shutil.copytree(moved, project.root)
    with pytest.raises(EngineError, match="requires approval"):
        require_trust(project.root, load_package(project.root, package.ref))
    with pytest.raises(EngineError, match="directory approval"):
        read_project(project, str(file), external=True)
    allow_external(project.root, directory)
    assert read_project(project, str(file), external=True) == "An external instruction"
    directory.rename(tmp_path / "old-external")
    directory.mkdir()
    file.write_text("Replaced")
    with pytest.raises(EngineError, match="directory approval"):
        read_project(project, str(file), external=True)


def test_rechecks_installed_bytes_before_execution(project):
    package = project.instances["study"].package
    trust_package(project.root, package.ref, package.digest)
    manifest = package.root / "extension.yaml"
    manifest.chmod(0o600)
    manifest.write_text(manifest.read_text(encoding="utf-8") + "\n# Changed bytes\n", encoding="utf-8")
    with pytest.raises(EngineError):
        require_trust(project.root, package)


def test_external_reads_require_declared_file_and_matching_directory(project, tmp_path):
    directory = tmp_path / "external"
    directory.mkdir()
    (directory / "docs").mkdir()
    description = directory / "docs" / "about.md"
    description.write_text("Project overview", encoding="utf-8")
    (directory / "AGENTS.md").write_text("External instructions", encoding="utf-8")
    (directory / "private.md").write_text("Private", encoding="utf-8")
    fields = project.instances["study"].config["project"]
    fields.update(description=str(description), instructions="../external/AGENTS.md", code=str(directory / "private.md"))

    with pytest.raises(EngineError) as denied:
        read_project(project, str(description), external=True)
    assert denied.value.code == "external_path_denied"
    assert allow_external(project.root, directory)["allowed"] is True
    assert read_project(project, str(description), external=True) == "Project overview"
    assert read_project(project, "../external/AGENTS.md", external=True) == "External instructions"
    with pytest.raises(EngineError):
        read_project(project, str(description))
    with pytest.raises(EngineError) as denied:
        read_project(project, str(directory / "private.md"), external=True)
    assert denied.value.code == "external_path_denied"

    # The canonical root is part of every grant.
    copied = tmp_path / "copied"
    copied.mkdir()
    with pytest.raises(EngineError, match="requires a directory approval"):
        read_project(replace(project, root=copied), str(description), external=True)
    shutil.rmtree(directory)
    assert allow_external(project.root, directory, revoke=True)["allowed"] is False
    directory.mkdir()
    with pytest.raises(EngineError) as denied:
        read_project(project, "../external/AGENTS.md", external=True)
    assert denied.value.code == "external_path_denied"


def test_missing_local_file_and_external_links(project, tmp_path):
    local = project.root / "local.md"
    local.write_text("Local", encoding="utf-8")
    assert read_project(project, "local.md") == "Local"
    assert read_project(project, str(local), external=True) == "Local"
    with pytest.raises(EngineError) as missing:
        read_project(project, "missing.md", external=True)
    assert missing.value.code == "missing_file"

    directory = tmp_path / "external"
    directory.mkdir()
    link = tmp_path / "link"
    link.symlink_to(directory, target_is_directory=True)
    with pytest.raises(EngineError):
        allow_external(project.root, link)
    allow_external(project.root, directory)
    external = directory / "instructions.md"
    external.symlink_to(local)
    project.instances["study"].config["project"]["instructions"] = str(external)
    with pytest.raises(EngineError):
        read_project(project, str(external), external=True)
    external.unlink()
    os.mkfifo(external)
    with pytest.raises(EngineError):
        read_project(project, str(external), external=True)


def test_hard_links_do_not_extend_an_approval(project, tmp_path):
    private = tmp_path / "outside.md"
    private.write_text("Outside approved paths", encoding="utf-8")
    shared = tmp_path / "shared"
    shared.mkdir()
    allow_external(project.root, shared)
    os.link(private, shared / "guide.md")
    os.link(private, project.root / "guide.md")
    project.instances["study"].config["project"]["instructions"] = "../shared/guide.md"

    for path, external in (("../shared/guide.md", True), ("guide.md", False), ("guide.md", True)):
        with pytest.raises(EngineError) as error:
            read_project(project, path, external=external)
        assert error.value.code == "invalid_path"


def test_config_must_be_private_and_outside_project(project, tmp_path, monkeypatch):
    package = project.instances["study"].package
    config = project.root / "config"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    with pytest.raises(EngineError) as failed:
        trust_package(project.root, package.ref, package.digest)
    assert failed.value.code == "invalid_grant_store"
    assert not config.exists()

    monkeypatch.setenv("XDG_CONFIG_HOME", "/" + str(config))
    with pytest.raises(EngineError):
        trust_package(project.root, package.ref, package.digest)
    assert not config.exists()

    target = tmp_path / "outside"
    target.mkdir()
    linked = tmp_path / "link"
    linked.symlink_to(target, target_is_directory=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(linked))
    with pytest.raises(EngineError):
        trust_package(project.root, package.ref, package.digest)
    assert not (target / "flowkit").exists()

    config = tmp_path / "user-config"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    trust_package(project.root, package.ref, package.digest)
    grants = config / "flowkit" / "grants"
    assert grants.stat().st_mode & 0o077 == 0
    path = next(grants.iterdir())
    os.link(path, project.root / "linked-grant.yaml")
    with pytest.raises(EngineError) as linked:
        require_trust(project.root, package)
    assert linked.value.code == "invalid_grant_store"
    (project.root / "linked-grant.yaml").unlink()
    data = path.read_bytes()
    path.unlink()
    forged = project.root / "grant.yaml"
    forged.write_bytes(data)
    path.symlink_to(forged)
    with pytest.raises(EngineError):
        require_trust(project.root, package)
