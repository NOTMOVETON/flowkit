from contextlib import nullcontext
import subprocess

import pytest

from flowkit.kernel.errors import KernelError
from flowkit.kernel.extensions import sources
from flowkit.kernel.extensions.sources import default_sources, parse_git, without_password
from flowkit.kernel import api
from flowkit.kernel.api import BUNDLED


def git(folder, *arguments):
    identity = ["-c", "user.name=T", "-c", "user.email=t@example.org", "-c", "init.defaultBranch=main"]
    subprocess.run(["git", *identity, *arguments], cwd=folder, check=True, capture_output=True)


@pytest.fixture
def repository(tmp_path, make_extension):
    """A bare repository: tag v1.0.0 at the root, and a later version in a folder."""
    work = make_extension("work")
    git(work, "init")
    git(work, "add", ".")
    git(work, "commit", "-m", "one")
    git(work, "tag", "v1.0.0")
    text = (work / "extension.yaml").read_text().replace("1.0.0", "1.1.0", 1)
    (work / "extension.yaml").write_text(text)
    git(work, "commit", "-am", "two")
    git(work, "checkout", "-b", "feature/nested")
    (work / "pack").mkdir()
    for name in ("extension.yaml", "instructions", "contracts", "scripts", "templates"):
        git(work, "mv", name, f"pack/{name}")
    git(work, "commit", "-m", "three")
    git(work, "checkout", "main")
    git(tmp_path, "clone", "--bare", str(work), "bare.git")
    return f"git+file://{tmp_path}/bare.git"


@pytest.mark.parametrize(("source", "expected"), [
    ("git+https://e.org/x.git", ("https://e.org/x.git", "HEAD", ".")),
    ("git+https://e.org/x.git@v1", ("https://e.org/x.git", "v1", ".")),
    ("git+ssh://git@e.org/x.git@feature/y#packs/a", ("ssh://git@e.org/x.git", "feature/y", "packs/a")),
])
def test_git_syntax(source, expected):
    assert parse_git(source) == expected


@pytest.mark.parametrize("source", [
    "git+ext::sh -c x", "git+/local", "git+https://e.org/x@--upload-pack=x", "git+https://e.org/x#../y",
    "git+https://e.org/x@a:b", "git+https://[x",
    "git+https://synthetic-user@e.org/x", "git+http://synthetic-user@e.org/x",
])
def test_git_syntax_rejects(source):
    with pytest.raises(KernelError):
        parse_git(source)


@pytest.mark.parametrize(("suffix", "version"), [
    ("", "1.1.0"), ("@v1.0.0", "1.0.0"), ("@feature/nested#pack", "1.1.0"),
])
def test_install_from_git(project, repository, suffix, version):
    result = project.ok("install", source=repository + suffix)
    assert result["extension"] == f"sample@{version}"
    assert result["source"] == repository + suffix


def test_git_failures_are_reported(project, repository):
    project.fails("install", "source_failed", source=repository + "@none")
    project.fails("install", "missing_file", source=repository + "#none")


def test_folder_and_bundled(tmp_path, make_extension):
    folder = make_extension()
    sources = default_sources(BUNDLED)
    with sources.fetch("sample-src", base=tmp_path) as fetched:
        assert (fetched.folder, fetched.source) == (folder, str(folder))
    with sources.fetch("bundled", base=tmp_path, extension_id="core") as fetched:
        assert (fetched.folder, fetched.source) == (BUNDLED / "core", "bundled")
    for source, code in (("bundled", "source_failed"), ("bundled:../x", "source_failed"),
                         ("missing", "source_failed"), ("ftp://e.org/x", "unsupported_source")):
        with pytest.raises(KernelError) as caught:
            with sources.fetch(source, base=tmp_path):
                pass
        assert caught.value.code == code


@pytest.mark.parametrize(("source", "expected"), [
    ("git+https://ann:s3cret@e.org/x.git@v1#a", "git+https://e.org/x.git@v1#a"),
    ("git+https://:s3cret@e.org/x", "git+https://e.org/x"),
    ("git+https://ann:s3/cret@e.org/x", "git+https://e.org/x"),
    ("git+https://ann:s3@cret@e.org:8080/x@v1", "git+https://e.org:8080/x@v1"),
    ("git+ann:s3cret@e.org/x", "git+ann@e.org/x"),
    ("git+https://ghp_s3cret@e.org/x@v1", "git+https://e.org/x@v1"),
    ("git+HTTP://synthetic-user@e.org/x@v1", "git+HTTP://e.org/x@v1"),
    ("git+https://synthetic%2Fuser@[::1]:8080/x@v1", "git+https://[::1]:8080/x@v1"),
    ("git+https://synthetic'token@e.org/x", "git+https://e.org/x"),
    ("git+ht\ttps://synthetic-user@e.org/x", "git+https://e.org/x"),
    ("git+https://synthetic\tuser@e.org/x", "git+https://e.org/x"),
    ("git+ssh://git:s3cret@e.org/x", "git+ssh://git@e.org/x"),
    ("git+https://e.org/x?token=s3cret#a", "git+https://e.org/x#a"),
    ("fatal: 'https://ann:s3cret@e.org/' not found", "fatal: 'https://e.org/' not found"),
])
def test_passwords_are_taken_out(source, expected):
    assert without_password(source) == expected


@pytest.mark.parametrize("source", [
    "git+ssh://git@e.org/x.git@v1", "git+https://e.org:8080/x@v1#a",
    "git+ssh://git@[::1]:22/x@v1", "git+file:///tmp/a:b@c", "../a:b@c", "bundled:authoring",
])
def test_an_address_without_a_password_stays(source):
    assert without_password(source) == source


def test_a_password_in_an_address_is_refused_and_not_repeated(project, monkeypatch):
    monkeypatch.setattr(sources.subprocess, "run", None)  # Git must not even be asked.
    for source in ("git+https://ann:s3cret@e.org/x", "https://ann:s3cret@e.org/x", "git+ann:s3cret@e.org/x",
                   "git+https://e.org/x?token=s3cret", "https://e.org/x.zip?token=s3cret"):
        error = project.fails("install", "unsupported_source", source=source)
        assert "s3cret" not in str(error)
    assert "s3cret" not in str(project.fails("install", "human_required", human=False,
                                             source="git+https://ann:s3cret@e.org/x"))


def test_http_userinfo_is_refused_before_git_or_confirmation(project, flowkit_home, monkeypatch):
    monkeypatch.setattr(sources.subprocess, "run", None)
    confirmations = []
    for address in ("git+https://synthetic-user@e.org/x@v1#pack", "git+HTTP://synthetic-user@e.org/x",
                    "https://synthetic-user@e.org/x", "git+https://synthetic-user@[::1]:443/x",
                    "git+https://synthetic-user:synthetic-password@e.org/x"):
        for human in (False, True):
            result = api.dispatch("install", {"source": address}, human=human, root=project.root,
                                  confirm=lambda text: confirmations.append(text) or True)
            assert result["error"]["code"] == ("unsupported_source" if human else "human_required")
            assert "synthetic-" not in str(result)
            if human:
                assert "@" not in result["error"]["details"]["source"].partition("/x")[0]
    assert not confirmations
    assert not (flowkit_home / "data/extensions/index.yaml").exists()
    assert "synthetic-" not in project.read("flowkit.yaml")


@pytest.mark.parametrize("present", [False, True])
def test_userinfo_that_is_recorded_in_a_project_is_not_shown(project, make_extension, present, monkeypatch):
    if present:
        project.ok("install", source=str(make_extension()))
    monkeypatch.setattr(sources.subprocess, "run", None)
    saved = ("format: 2\nextensions:\n  sample: {version: 1.0.0, "
             "source: 'git+https://synthetic-user@e.org/x'}\n")
    project.write("flowkit.yaml", saved)
    asked = []
    [item] = project.ok("status")["extensions"]
    assert item["source"] == "git+https://e.org/x" and "flowkit.yaml" in item["source_warning"]
    report = project.ok("extensions")
    result = api.dispatch("sync", {}, session="s1", human=True, root=project.root,
                          confirm=lambda text: asked.append(text) or True)
    [failed] = result["error"]["details"]["extensions"]
    assert failed["problem"]["code"] == "unsupported_source"
    assert result["error"]["code"] == "sync_failed"
    assert "synthetic-user" not in str((item, report, asked, result))
    assert "git+https://e.org/x" in asked[0]
    assert project.read("flowkit.yaml") == saved


def test_an_old_index_does_not_pass_userinfo_to_a_project_or_a_new_index(sample, flowkit_home, make_extension):
    index = flowkit_home / "data/extensions/index.yaml"
    previous = sample.ok("extensions")["installed"][0]["source"]
    saved = index.read_text().replace(previous, "git+https://synthetic-user@e.org/x")
    index.write_text(saved)
    [listed] = sample.ok("extensions")["installed"]
    assert listed["source"] == "git+https://e.org/x" and index.read_text() == saved
    sample.ok("connect", extension="sample", folder="ns")
    assert sample.yaml("flowkit.yaml")["extensions"]["sample"]["source"] == "git+https://e.org/x"
    sample.ok("install", source=str(make_extension("next", version="1.1.0")))
    assert "synthetic-user" not in index.read_text()


@pytest.mark.parametrize("target", ["project", "index"])
def test_a_yaml_syntax_error_does_not_quote_legacy_userinfo(sample, flowkit_home, target):
    text = "format: 2\nextensions:\n  sample: [git+https://synthetic-user@e.org/x\n"
    if target == "project":
        sample.write("flowkit.yaml", text)
        error = sample.fails("status", "invalid_yaml")
    else:
        (flowkit_home / "data/extensions/index.yaml").write_text(text)
        error = sample.fails("extensions", "invalid_yaml")
    assert "synthetic-user" not in str(error) and error["details"]["line"] > 0


def test_git_messages_lose_userinfo(project, monkeypatch):
    def run(arguments, **options):
        return subprocess.CompletedProcess(arguments, 128, "", "fatal: no access to "
                                           "'https://synthetic-user@e.org/x/' or 'http://ann:s3cret@e.org/x/'")

    monkeypatch.setattr(sources.subprocess, "run", run)
    error = project.fails("install", "source_failed", source="git+https://e.org/x")
    assert "https://e.org/x/" in error["message"] and "http://e.org/x/" in error["message"]
    assert "synthetic-user" not in str(error) and "s3cret" not in str(error)



def test_extensions_report_registered_source_kinds(project, make_extension, repository, monkeypatch):
    folder = make_extension("archive-payload", id="archived", feedback="mailto:author@example.org")

    class ArchiveSource:
        name = "archive"

        def accepts(self, source):
            return source == "archive:local"

        def fetch(self, source, base, extension_id):
            return nullcontext(sources.Fetched(folder, source))

    def with_archive(shipped):
        registered = default_sources(shipped)
        registered.register(ArchiveSource())
        return registered

    monkeypatch.setattr(api, "default_sources", with_archive)
    project.ok("install", source="archive:local")
    project.ok("install", source="bundled:authoring")
    project.ok("install", source=repository)
    listed = project.ok("extensions")
    assert listed["core_source"] == {"extension": "core@1.0.0", "kind": "bundled"}
    by_id = {node["extension"].split("@")[0]: node for node in listed["installed"]}
    assert by_id["authoring"]["kind"] == "bundled"
    assert by_id["sample"]["kind"] == "git"
    assert by_id["sample"]["source"] == repository
    assert by_id["archived"]["kind"] == "archive"
    assert by_id["archived"]["source"] == "archive:local"
    assert by_id["archived"]["feedback"] == "mailto:author@example.org"
