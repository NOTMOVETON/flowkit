import subprocess

import pytest

from flowkit.kernel.errors import KernelError
from flowkit.kernel.extensions.sources import default_sources, parse_git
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
    "git+https://e.org/x@a:b",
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
