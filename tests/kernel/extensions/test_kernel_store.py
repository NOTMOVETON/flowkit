import pytest
import yaml


def store(home):
    return home / "data/extensions"


def test_install_records_source_and_digest(project, make_extension, flowkit_home):
    folder = make_extension()
    (folder / ".git").mkdir()
    (folder / "__pycache__").mkdir()
    result = project.ok("install", source=str(folder))
    assert result["status"] == "installed"
    assert result["approved_operations"] == [
        {"name": "record", "description": "Save a source", "handler": "scripts/record.py"}]
    index = yaml.safe_load((store(flowkit_home) / "index.yaml").read_text())
    record = index["extensions"]["sample@1.0.0"]
    assert (record["source"], record["digest"]) == (str(folder), result["digest"])
    assert sorted(item.name for item in (store(flowkit_home) / "sample/1.0.0").iterdir()) == [
        "contracts", "extension.yaml", "instructions", "scripts", "templates"]
    assert project.ok("install", source=str(folder))["status"] == "unchanged"


def test_same_version_with_other_content_conflicts(sample, make_extension):
    changed = make_extension(files={"instructions/method.md": "Other\n"})
    error = sample.fails("install", "version_conflict", source=str(changed))
    assert error["details"]["installed"] != error["details"]["candidate"]
    sample.ok("install", source=str(make_extension(version="1.10.0")))
    sample.ok("install", source=str(make_extension(version="1.9.0")))
    listed = [item["extension"] for item in sample.ok("extensions")["installed"]]
    assert listed == ["sample@1.0.0", "sample@1.9.0", "sample@1.10.0"]


def test_changed_files_need_approval_again_and_reinstall_restores_them(sample, make_extension, flowkit_home):
    handler = store(flowkit_home) / "sample/1.0.0/scripts/record.py"
    handler.write_text("print('changed')\n")
    item = sample.ok("extensions")["installed"][0]
    assert item["modified"] is True and item["code_approved"] is False
    sample.ok("approve", extension="sample")
    assert sample.ok("extensions")["installed"][0]["code_approved"] is True
    first_source = item["source"]
    restored = sample.ok("install", source=str(make_extension("another-source")))
    assert restored["status"] == "restored" and restored["source"] == first_source
    item = sample.ok("extensions")["installed"][0]
    assert item["source"] == first_source
    assert "modified" not in item and item["code_approved"] is True


def test_unexpected_files_in_the_store_are_refused(sample, flowkit_home):
    (store(flowkit_home) / "sample/1.0.0/scripts/__pycache__").mkdir()
    assert sample.ok("extensions")["installed"][0]["problem"]["code"] == "extension_integrity"


def test_uninstall(sample, make_extension, flowkit_home):
    sample.ok("install", source=str(make_extension(version="2.0.0")))
    error = sample.fails("uninstall", "version_required", extension="sample")
    assert error["details"]["installed"] == ["sample@1.0.0", "sample@2.0.0"]
    sample.ok("uninstall", extension="sample@1.0.0")
    assert sample.ok("uninstall", extension="sample")["extension"] == "sample@2.0.0"
    assert not (store(flowkit_home) / "sample").exists()
    sample.fails("uninstall", "extension_not_installed", extension="sample")


def test_core_cannot_be_replaced(project, make_extension):
    project.fails("install", "reserved_id", source=str(make_extension(id="core", state=None, relations=None)))
    project.fails("install", "reserved_id", source="bundled:core")


@pytest.mark.parametrize("make", ["missing", "symlink"])
def test_bad_folders(project, make_extension, make):
    folder = make_extension()
    if make == "missing":
        (folder / "extension.yaml").unlink()
        project.fails("install", "missing_file", source=str(folder))
    else:
        (folder / "link.md").symlink_to("/etc/passwd")
        project.fails("install", "invalid_path", source=str(folder))
