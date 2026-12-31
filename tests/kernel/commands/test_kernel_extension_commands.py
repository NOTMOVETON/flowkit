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
