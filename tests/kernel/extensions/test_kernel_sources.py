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
    ("git+https://ann:s3cret@e.org/x.git@v1#a", "git+https://ann@e.org/x.git@v1#a"),
    ("git+https://:s3cret@e.org/x", "git+https://e.org/x"),
    ("git+https://ann:s3/cret@e.org/x", "git+https://ann@e.org/x"),
    ("git+https://ann:s3@cret@e.org:8080/x@v1", "git+https://ann@e.org:8080/x@v1"),
    ("git+ann:s3cret@e.org/x", "git+ann@e.org/x"),
    ("git+https://ghp_s3cret@e.org/x@v1", "git+https://e.org/x@v1"),
    ("git+https://e.org/x?token=s3cret#a", "git+https://e.org/x#a"),
    ("fatal: 'https://ann:s3cret@e.org/' not found", "fatal: 'https://ann@e.org/' not found"),
])
def test_passwords_are_taken_out(source, expected):
    assert without_password(source) == expected


@pytest.mark.parametrize("source", [
    "git+ssh://git@e.org/x.git@v1", "git+https://ann@e.org:8080/x@v1", "git+https://e.org:8080/x@v1#a",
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


def test_a_password_that_is_recorded_already_is_not_shown(project, make_extension):
    project.write("flowkit.yaml", "format: 2\nextensions:\n  sample: {version: 1.0.0, "
                  "source: 'git+https://ann:s3cret@e.org/x'}\n")
    asked = []
    for command in ("status", "sync"):
        result = api.dispatch(command, {}, session="s1", human=True, root=project.root,
                              confirm=lambda text: asked.append(text) or True)
        assert "git+https://ann@e.org/x" in str(result) and "s3cret" not in str(result)
    assert "git+https://ann@e.org/x" in asked[0] and "s3cret" not in asked[0]


def test_git_messages_lose_passwords(project, monkeypatch):
    def run(arguments, **options):
        return subprocess.CompletedProcess(arguments, 128, "", "fatal: no access to 'https://ann:s3cret@e.org/x/'")

    monkeypatch.setattr(sources.subprocess, "run", run)
    error = project.fails("install", "source_failed", source="git+https://e.org/x")
    assert "https://ann@e.org/x/" in error["message"] and "s3cret" not in str(error)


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
