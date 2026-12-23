from pathlib import Path

import pytest

from flowkit.engine.model import EngineError, Package
from flowkit.engine.packages import project as loader


MANIFEST = "flowkit.yaml"


@pytest.fixture
def project_root(tmp_path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()

    def load_package(project_root, ref):
        if ref not in {"practice@1.0.0", "practice@1.1.0", "other@1.0.0"}:
            raise EngineError("unknown_package", "Release is not installed", ref=ref)
        return Package(ref, project_root / "packages" / ref, {}, "test-digest")

    monkeypatch.setattr(loader, "load_package", load_package)
    monkeypatch.setattr(loader, "_validate_project", lambda project: None)
    return root


def write_manifest(root: Path, source: str) -> Path:
    path = root / MANIFEST
    path.write_bytes(source.encode("utf-8"))
    return path


def test_root_and_nested_instances_share_package_but_have_local_config(project_root):
    write_manifest(project_root, """format: 1
entry: [lab.study, core]
instances:
  core: {package: practice@1.0.0}
spaces:
  topics:
    instructions: This belongs to topics.
    spaces:
      notes:
        instances:
          study: {package: practice@1.0.0, notes: false}
  lab:
    instructions: This belongs to lab.
    instances:
      study:
        package: practice@1.0.0
        project:
          code: ../external-code
          description: ../external-code/project.md
          instructions: ../external-code/AGENTS.md
          documentation: docs
""")
    project = loader.load_project(project_root)
    assert list(project.instances) == ["core", "topics.notes.study", "lab.study"]
    assert list(project.spaces) == ["topics", "topics.notes", "lab"]
    assert project.config["entry"] == ["lab.study", "core"]
    assert project.instances["core"].space == {}
    assert project.instances["topics.notes.study"].space == project.spaces["topics.notes"]
    assert "instructions" not in project.instances["topics.notes.study"].space
    lab = project.instances["lab.study"]
    assert lab.space["instructions"] == "This belongs to lab."
    assert lab.config["project"]["code"] == "../external-code"
    assert lab.package is project.instances["core"].package
    assert project.instances["topics.notes.study"].config["notes"] is False


@pytest.mark.parametrize("declarations", [
    "format: true\n",
    "format: '1'\n",
    "format: 2\n",
    "format: 1\nextra: 1\n",
    "format: 1\ninstances: []\n",
    "format: 1\ninstances: {bad.name: {package: practice@1.0.0}}\n",
    "format: 1\ninstances: {study: {package: practice@*}}\n",
    "format: 1\ninstances: {study: {package: practice@1.0.0, notes: 'true'}}\n",
    "format: 1\ninstances: {study: {package: practice@1.0.0, project: {unknown: x}}}\n",
    "format: 1\ninstances: {study: {package: practice@1.0.0, delegation: {extra: x}}}\n",
    "format: 1\nspaces: {lab: {unexpected: x}}\n",
    "format: 1\ninstances: {lab: {package: practice@1.0.0}}\nspaces: {lab: {}}\n",
    "format: 1\ninstances: {study: {package: practice@1.0.0}}\nentry: study\n",
    "format: 1\ninstances: {study: {package: practice@1.0.0}}\nentry: [other]\n",
    "format: 1\ninstances: {study: {package: practice@1.0.0}}\nentry: [study, study]\n",
    "format: 1\ninstances: {study: {package: practice@1.0.0}}\nentry: [{}]\n",
    "format: 1\ninstances: {study: {package: practice@1.0.0}, study: {package: practice@1.1.0}}\n",
    "format: 1\nspaces: &loop {lab: {spaces: *loop}}\n",
    "format: 1\ninstances: {study: {package: practice@3.0.0}}\n",
])
def test_invalid_declarations_are_rejected(project_root, declarations):
    manifest = write_manifest(project_root, declarations)
    with pytest.raises(EngineError):
        loader.load_project(project_root)
    assert manifest.read_bytes() == declarations.encode()


@pytest.mark.parametrize("scalar", ["practice@1.0.0", "'practice@1.0.0'", '"practice@1.0.0"', '!!str "practice@1.0.0"', '&release "practice@1.0.0"'])
def test_select_and_rollback_preserve_yaml(project_root, scalar):
    source = f"""# réglages
format: 1
entry: [team.study]
spaces:
  team:
    instances:
      study: {{package: {scalar}, name: Active}} # active release
  personal:
    instances:
      study: {{package: practice@1.0.0}} # keep this release
""".replace("\n", "\r\n")
    manifest = write_manifest(project_root, source)
    updated = source.replace(scalar, scalar.replace("1.0.0", "1.1.0"), 1)
    assert loader.select_package(project_root, "team.study", "practice@1.1.0", "practice@1.0.0") == {
        "address": "team.study", "previous": "practice@1.0.0", "ref": "practice@1.1.0", "status": "selected",
    }
    assert manifest.read_bytes() == updated.encode()
    project = loader.load_project(project_root)
    assert project.instances["team.study"].package.ref == "practice@1.1.0"
    assert project.instances["personal.study"].package.ref == "practice@1.0.0"
    assert loader.select_package(project_root, "team.study", "practice@1.0.0", "practice@1.1.0")["status"] == "selected"
    assert manifest.read_bytes() == source.encode()


@pytest.mark.parametrize("source", [
    "format: 1\ninstances:\n  first: {package: &release practice@1.0.0}\n  second: {package: *release}\n",
    "format: 1\ninstances:\n  first: &binding {package: practice@1.0.0}\n  second: *binding\n",
    "format: 1\ninstances:\n  first: {package: &release practice@1.0.0, description: *release}\n",
])
def test_shared_alias_selection_is_rejected(project_root, source):
    manifest = write_manifest(project_root, source)
    with pytest.raises(EngineError, match="alias") as error:
        loader.select_package(project_root, "first", "practice@1.1.0", "practice@1.0.0")
    assert error.value.code == "shared_binding"
    assert manifest.read_bytes() == source.encode()


def test_selection_validates_candidate_before_publication(project_root, monkeypatch):
    source = "format: 1\ninstances:\n  study: {package: practice@1.0.0}\n"
    manifest = write_manifest(project_root, source)
    seen = []

    def reject_candidate(project):
        seen.append(project.instances["study"].package.ref)
        assert manifest.read_bytes() == source.encode()
        raise EngineError("invalid_use", "Local use target does not exist in this release")

    monkeypatch.setattr(loader, "_validate_project", reject_candidate)
    with pytest.raises(EngineError, match="Local use target"):
        loader.select_package(project_root, "study", "practice@1.1.0", "practice@1.0.0")
    assert seen == ["practice@1.1.0"]
    assert manifest.read_bytes() == source.encode()


@pytest.mark.parametrize("address,ref,expected,code", [
    ("missing", "practice@1.1.0", "practice@1.0.0", "unknown_instance"),
    ("study", "practice@1.1.0", "practice@1.1.0", "stale_selection"),
    ("study", "other@1.0.0", "practice@1.0.0", "package_mismatch"),
    ("study", "practice@2.0.0", "practice@1.0.0", "unknown_package"),
    ("study", "practice@*", "practice@1.0.0", "invalid_reference"),
])
def test_invalid_selection_leaves_manifest_intact(project_root, address, ref, expected, code):
    source = "format: 1\ninstances: {study: {package: practice@1.0.0}}\n"
    manifest = write_manifest(project_root, source)
    with pytest.raises(EngineError) as error:
        loader.select_package(project_root, address, ref, expected)
    assert error.value.code == code
    assert manifest.read_bytes() == source.encode()


def test_unchanged_selection_does_not_write(project_root, monkeypatch):
    write_manifest(project_root, "format: 1\ninstances: {study: {package: practice@1.0.0}}\n")

    def unexpected_write(*args):
        pytest.fail("Selection must preserve the existing file when unchanged")

    monkeypatch.setattr(loader, "write_text", unexpected_write)
    assert loader.select_package(project_root, "study", "practice@1.0.0", "practice@1.0.0")["status"] == "unchanged"


def test_external_edit_detected_before_publication(project_root, monkeypatch):
    source = "format: 1\ninstances: {study: {package: practice@1.0.0}}\n"
    manifest = write_manifest(project_root, source)
    edited = "# user edit\n" + source
    monkeypatch.setattr(loader, "_validate_project", lambda project: write_manifest(project_root, edited))
    with pytest.raises(EngineError) as error:
        loader.select_package(project_root, "study", "practice@1.1.0", "practice@1.0.0")
    assert error.value.code == "stale_selection"
    assert manifest.read_bytes() == edited.encode()


def test_empty_spaces_and_project_are_valid(project_root):
    write_manifest(project_root, "format: 1\nentry: []\nspaces: {lab: {spaces: {plans: {}}}}\n")
    project = loader.load_project(project_root)
    assert project.instances == {}
    assert list(project.spaces) == ["lab", "lab.plans"]


@pytest.mark.parametrize("line_end", ["\n", "\r", "\r\n"])
def test_select_preserves_block_scalar_and_comment(project_root, line_end):
    source = """format: 1
instances:
  study:
    package: >- # practice@1.0.0 was the initial release
      practice@1.0.0
    description: Current method
""".replace("\n", line_end)
    manifest = write_manifest(project_root, source)
    loader.select_package(project_root, "study", "practice@1.1.0", "practice@1.0.0")
    updated = source.replace("      practice@1.0.0", "      practice@1.1.0")
    assert manifest.read_bytes() == updated.encode()


def test_switch_installed_release_with_real_project(example_root, tmp_path):
    import shutil

    from flowkit.engine.packages import install_package

    source = tmp_path / "next-demo"
    shutil.copytree(example_root / "packages/demo", source)
    manifest = source / "extension.yaml"
    manifest.write_text(manifest.read_text().replace("version: 1.0.0", "version: 1.1.0"))
    install_package(example_root, source)
    original = (example_root / MANIFEST).read_bytes()
    result = loader.select_package(example_root, "lab.code", "demo@1.1.0", "demo@1.0.0")
    assert result["status"] == "selected"
    assert (example_root / MANIFEST).read_bytes() == original.replace(b"demo@1.0.0", b"demo@1.1.0", 1)
    project = loader.load_project(example_root)
    assert project.instances["lab.code"].package.ref == "demo@1.1.0"
    assert project.instances["sandbox.code"].package.ref == "demo@1.0.0"
    loader.select_package(example_root, "lab.code", "demo@1.0.0", "demo@1.1.0")
    assert (example_root / MANIFEST).read_bytes() == original
