def test_validate(project, make_extension):
    result = project.ok("validate", human=False, folder=str(make_extension()))
    assert result["valid"] is True and result["skills"] == ["investigate", "check"]
    project.fails("validate", "unknown_assembly", folder=str(make_extension(entry="none")))


def test_validate_the_bundled_core(project, core):
    result = project.ok("validate", folder=str(core.root))
    assert result["extension"] == "core@1.0.0" and result["types"] == ["note"] and result["state"] == ["works"]
    assert result["relations"] == ["based_on", "part_of", "requires", "refines", "illustrates", "about"]


def test_install_works_without_a_project(make_extension, monkeypatch):
    from flowkit.kernel import api

    folder = make_extension()
    monkeypatch.chdir(folder.parent)
    assert api.dispatch("install", {"source": "sample-src"}, human=True)["source"] == str(folder)
    listed = api.dispatch("extensions", {})
    assert [item["extension"] for item in listed["installed"]] == ["sample@1.0.0"] and "project" not in listed


def test_approve_and_unapprove(sample):
    assert sample.ok("extensions")["installed"][0]["code_approved"] is True
    assert sample.ok("unapprove", extension="sample")["changed"] is True
    assert sample.ok("extensions")["installed"][0]["code_approved"] is False
    result = sample.ok("approve", extension="sample@1.0.0")
    assert result["approved_operations"][0]["name"] == "record"
    assert sample.ok("extensions")["installed"][0]["code_approved"] is True
    sample.fails("approve", "invalid_request")
    sample.fails("approve", "invalid_request", extension="sample", path="x")
    sample.fails("approve", "extension_not_installed", extension="other")


def test_extension_without_operations_needs_no_approval(project, make_extension):
    skills = {"do": {"description": "x", "instructions": "method"}}
    project.ok("install", source=str(make_extension(operations=None, skills=skills)))
    project.ok("unapprove", extension="sample")
    assert project.ok("extensions")["installed"][0]["code_approved"] is True


def test_uninstall_forgets_the_approval(sample, make_extension):
    sample.ok("uninstall", extension="sample")
    sample.write("flowkit.yaml", f"format: 2\nextensions:\n  sample: {{version: 1.0.0, source: {make_extension()}}}\n")
    assert sample.ok("sync")["extensions"][0]["code_approved"] is False


def _sources(project, folder, digest=None):
    """Declare the sample extension as somebody else's checkout of the project would."""
    extra = f", digest: {digest}" if digest else ""
    project.write("flowkit.yaml", f"format: 2\nextensions:\n  sample: {{version: 1.0.0, source: {folder}{extra}}}\n")


def test_what_comes_with_flowkit_has_no_digest(project):
    """Two machines may have releases of FlowKit whose bundled files differ under the same version."""
    installed = project.ok("install", source="bundled:authoring")
    version = installed["extension"].split("@")[1]
    project.ok("connect", extension="authoring", folder="one")
    assert project.yaml("flowkit.yaml")["extensions"]["authoring"] == {"version": version, "source": "bundled"}
    project.ok("uninstall", extension=installed["extension"])
    done = project.ok("sync")
    assert done["extensions"][0]["status"] == "installed" and "digest_hint" not in done


def test_connect_records_the_digest(sample):
    sample.ok("connect", extension="sample", folder="one")
    [installed] = sample.ok("extensions")["installed"]
    assert sample.yaml("flowkit.yaml")["extensions"]["sample"] == {
        "version": "1.0.0", "source": installed["source"],
        "digest": sample.ok("install", source=installed["source"])["digest"]}


def test_sync_refuses_other_files_under_the_same_version(sample, make_extension):
    folder = make_extension()
    digest = sample.ok("install", source=str(folder))["digest"]
    sample.ok("uninstall", extension="sample")
    (folder / "instructions/method.md").write_text("Another method\n")
    _sources(sample, folder, digest)
    [failed] = sample.fails("sync", "sync_failed")["details"]["extensions"]
    assert failed["problem"]["code"] == "source_mismatch" and failed["problem"]["details"]["expected"] == digest
    assert sample.ok("extensions")["installed"] == []
    _sources(sample, folder, failed["problem"]["details"]["actual"])
    result = sample.ok("sync")
    assert result["extensions"][0]["status"] == "installed" and "digest_hint" not in result


def test_sync_names_an_installed_copy_with_other_files(sample, make_extension):
    _sources(sample, make_extension(), "0" * 64)
    [failed] = sample.fails("sync", "sync_failed")["details"]["extensions"]
    assert failed["problem"]["code"] == "version_conflict"
    sample.ok("uninstall", extension="sample")
    assert sample.fails("sync", "sync_failed")["details"]["extensions"][0]["problem"]["code"] == "source_mismatch"


def test_sync_without_a_recorded_digest_says_so(sample, make_extension):
    folder = make_extension()
    _sources(sample, folder)
    assert "digest_hint" not in sample.ok("sync")  # Nothing was fetched.
    sample.ok("uninstall", extension="sample")
    hint = sample.ok("sync")["digest_hint"]
    assert sample.ok("install", source=str(folder))["digest"] in hint


def test_a_mapping_among_assembly_names_disables_one_instance(sample):
    for folder in ("one", "two"):
        sample.ok("connect", extension="sample", folder=folder)
    sample.write("one/instance.yaml", "format: 1\nextension: sample\nskills:\n  investigate:\n    replace:\n"
                 "      method: [{text: Mine}]\n")
    assert sample.reason("one") == "invalid_assembly"
    assert list(sample.addresses().values()) == ["two"]


def test_validate_refuses_what_open_would(project, make_extension):
    skills = {"do": {"description": "x", "instructions": "method", "use": {
        "check": {"target": "check", "instructions": {"state_fields": ["works"]}}}},
        "check": {"description": "x", "instructions": "method"}}
    project.fails("validate", "invalid_assembly", folder=str(make_extension(skills=skills)))
