"""``merge-file`` as a command and as the merge driver of a real repository."""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

import pytest

import flowkit
from flowkit.kernel import api
from flowkit.kernel.io.paths import UserPaths

SOURCE = Path(flowkit.__file__).resolve().parents[1]


@pytest.fixture
def versions(lab, monkeypatch):
    folder = lab.root
    monkeypatch.chdir(folder)

    def write(**texts):
        for name, now in texts.items():
            (folder / name).write_text(f"format: 1\nworks:\n  x:\n    title: X\n    status: open\n    now: {now}\n")
        return {**{name: name for name in texts}, "path": "a/state/works.yaml"}
    return write


def test_the_command_writes_our_file(lab, versions):
    args = versions(base="One", ours="Two", theirs="Three")
    [conflict] = lab.fails("merge-file", "merge_conflict", **args)["conflicts"]
    assert conflict == {"field": "works.x.now", "base": "One", "ours": "Two", "theirs": "Three"}
    assert "now: Two" in Path("ours").read_text()
    result = lab.ok("merge-file", take="theirs", **args)
    assert (result["taken"], result["resolved"]) == ("theirs", [conflict]) and "now: Three" in Path("ours").read_text()
    args = versions(base="One", ours="One", theirs="Three")
    assert lab.ok("merge-file", **args) == {"ok": True, "path": "a/state/works.yaml"}
    assert Path("ours").read_text() == Path("theirs").read_text()
    lab.fails("merge-file", "missing_file", **{**args, "base": "none"})
    Path("link").symlink_to("ours")
    lab.fails("merge-file", "invalid_path", **{**args, "ours": "link"})
    assert not Path("a/state/works.yaml").exists()


def test_merge_file_cannot_touch_the_settings_or_approvals_of_the_user(lab, versions, flowkit_home):
    args = versions(base="One", ours="Two", theirs="Three")
    config = flowkit_home / "config/config.yaml"
    config.write_text("search: {external: false}\n")
    Path("wanted").write_text("search: {external: true}\n")
    [approval, *_] = (flowkit_home / "config/approvals").iterdir()
    before = {path: path.read_bytes() for path in (config, approval)}
    for target in before:
        for path in (args["path"], str(target)):
            lab.fails("merge-file", "project_not_found" if path != args["path"] else "invalid_path",
                      base=str(target), ours=str(target), theirs="wanted", path=path, take="theirs")
    # Not even when FlowKit keeps its files below a folder that is a project itself.
    (flowkit_home.parent / "flowkit.yaml").write_text("format: 2\n")
    lab.fails("merge-file", "invalid_path", base="base", ours=str(config), theirs="wanted", path=str(config))
    assert before == {path: path.read_bytes() for path in before}


@pytest.mark.parametrize("path", ["a/n.md", "a/instance.yaml", "flowkit.yaml", ".flowkit/x.yaml", "a/state/none.yaml",
                                  "a/state", "../project/a/state/none.yaml", "c/map.yaml", "link/map.yaml"])
def test_merge_file_knows_only_the_files_of_instances(lab, versions, path):
    args = versions(base="One", ours="One", theirs="Three")
    Path("link").symlink_to("a")
    lab.fails("merge-file", "invalid_path", **{**args, "path": path})


def test_versions_lie_in_the_same_project(lab, versions, tmp_path):
    args = versions(base="One", ours="One", theirs="Three")
    outside = tmp_path / "elsewhere"
    for folder in (outside, lab.root / ".flowkit", lab.root / ".git", lab.root / "inner"):
        folder.mkdir(exist_ok=True)
        (folder / ".merge_file_x").write_text("format: 1\n")
    (lab.root / "inner/flowkit.yaml").write_text("format: 2\n")
    for ours in (outside / ".merge_file_x", ".flowkit/.merge_file_x", ".git/.merge_file_x", "inner/.merge_file_x"):
        lab.fails("merge-file", "invalid_path", **{**args, "ours": str(ours)})


def test_files_of_an_instance_that_cannot_be_loaded_are_still_merged(lab, versions):
    args = versions(base="One", ours="One", theirs="Three")
    lab.set("works.x", "title=X")
    lab.workspace.write("a/instance.yaml", "format: 1\nextension: gone\n")
    lab.ok("merge-file", **args)


def test_an_unfinished_merge_breaks_the_instance_and_says_what_to_do(lab, git):
    git("init", "--quiet", "-b", "main")
    lab.workspace.write(".gitignore", ".flowkit/\n")
    lab.set("works.x", "title=X", "now=One")
    lab.note("base.md")
    git("add", "project")
    git("commit", "--quiet", "-m", "base")
    git("checkout", "--quiet", "-b", "side")
    lab.note("side.md")
    lab.set("works.x", "now=Side")
    git("add", "project")
    git("commit", "--quiet", "-m", "side")
    git("checkout", "--quiet", "main")
    lab.note("main.md")
    git("add", "project")
    git("commit", "--quiet", "-m", "main")
    assert git("merge", "side", check=False).returncode == 1
    [broken] = lab.ok("status")["broken"]
    assert broken["address"] == "a" and broken["reason"]["code"] == "unresolved_merge"
    assert "Unresolved git merge in a/map.yaml" in broken["reason"]["message"]
    assert "Unresolved git merge in a/map.yaml" in lab.text()
    assert lab.ok("problems", all=True)["broken"] == [broken]
    assert lab.fails("map", "broken_instance", instance="a")["reason"]["code"] == "unresolved_merge"
    # The first way out: the driver, then the merge of this file again.
    lab.ok("setup-git")
    git("checkout", "--merge", "--", "project/a/map.yaml")
    assert set(lab.workspace.yaml("a/map.yaml")["files"]) == {"base.md", "main.md", "side.md"}
    assert lab.ok("status")["broken"] == []


@pytest.fixture
def git(lab, tmp_path, monkeypatch):
    """The project below the top of a repository, with ``flowkit`` on the path."""
    tools = tmp_path / "bin"
    tools.mkdir()
    program = tools / "flowkit"
    program.write_text(f'#!/bin/sh\nPYTHONPATH="{SOURCE}" exec "{sys.executable}" -m flowkit.adapters.cli "$@"\n')
    program.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    for key in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{key}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{key}_EMAIL", "test@example.org")

    def run(*arguments, check=True):
        done = subprocess.run(["git", "-C", str(lab.root.parent), *arguments], capture_output=True, text=True)
        assert not check or done.returncode == 0, done.stderr + done.stdout
        return done
    return run


def test_setup_needs_a_repository(lab):
    lab.fails("setup-git", "not_a_repository")


def test_setup_is_repeatable_and_keeps_other_lines(lab, git):
    git("init", "--quiet", "-b", "main")
    lab.workspace.write(".gitattributes", "*.png binary")
    lab.workspace.write("b/instance.yaml", "format: 1\nextension: sample\n"
                        "places: {state: 'my [state]', archive: old}\nstate: {plan: false}\n")
    done = lab.ok("setup-git")
    assert done["changed"] and done["files"] == [
        "a/archive/works.yaml", "a/map.yaml", "a/state/plan.yaml", "a/state/queue.yaml", "a/state/works.yaml",
        "b/map.yaml", "b/my [state]/queue.yaml", "b/my [state]/works.yaml", "b/old/works.yaml"]
    text = lab.workspace.read(".gitattributes")
    assert text.startswith("*.png binary\n# FlowKit") and text.count("merge=flowkit") == 9
    assert not lab.ok("setup-git")["changed"] and lab.workspace.read(".gitattributes") == text
    assert git("config", "--local", "merge.flowkit.driver").stdout == done["driver"] + "\n"
    assert done["driver"].startswith('set -- %O %A %B %P; o=$(flowkit merge-file -- "$@" 2>&1);')

    def driver(path):
        return git("check-attr", "merge", "--", f"project/{path}").stdout.rsplit(": ", 1)[1].strip()

    assert driver("b/my [state]/works.yaml") == driver("a/map.yaml") == "flowkit"
    assert driver("map.yaml") == driver("b/my s/works.yaml") == driver("a/notes/map.yaml") == "unspecified"
    lab.workspace.write(".gitattributes", text + "*.txt text\n")
    lab.ok("disconnect", address="b")
    assert not lab.ok("setup-git")["changed"], "disconnect has done it already"
    text = lab.workspace.read(".gitattributes")
    assert text.count("merge=flowkit") == 5 and text.endswith("*.txt text\n") and text.startswith("*.png")


def test_a_real_merge_uses_the_driver(lab, git):
    git("init", "--quiet", "-b", "main")
    lab.workspace.write(".gitignore", ".flowkit/\n")
    lab.ok("setup-git")
    lab.set("works.x", "title=X", "now=One")
    lab.set("works.y", "title=Y")
    git("add", "project")
    git("commit", "--quiet", "-m", "base")
    git("checkout", "--quiet", "-b", "side")
    lab.set("works.x", "question=Why?")
    lab.set("works.y", "status=done", "outcome=Yes")
    lab.note("side.md")
    git("add", "project")
    git("commit", "--quiet", "-m", "side")
    git("checkout", "--quiet", "main")
    lab.set("works.x", "now=Two")
    lab.set("works.z", "title=Z", "status=done", "outcome=No")
    lab.note("main.md")
    git("add", "project")
    git("commit", "--quiet", "-m", "main")
    git("merge", "--quiet", "-m", "merged", "side")
    assert (lab.works()["x"]["now"], lab.works()["x"]["question"], list(lab.works())) == ("Two", "Why?", ["x"])
    assert set(lab.workspace.yaml("a/map.yaml")["files"]) == {"main.md", "side.md"}
    assert lab.archive().keys() == {"y", "z"}
    [checked, _] = lab.ok("check")["instances"]
    assert checked == {"instance": "a", "unchanged": 2}

    git("checkout", "--quiet", "-b", "other")
    lab.set("works.x", "now=Three")
    git("commit", "--quiet", "-am", "other")
    git("checkout", "--quiet", "main")
    lab.ok("state", instance="a")
    lab.set("works.x", "now=Four", "question=How?")
    git("commit", "--quiet", "-am", "main again")
    done = git("merge", "other", check=False)
    assert done.returncode == 1 and "merge_conflict" in done.stderr + done.stdout
    assert (lab.works()["x"]["now"], lab.works()["x"]["question"]) == ("Four", "How?")
    assert "UU project/a/state/works.yaml" in git("status", "--porcelain").stdout


def test_setup_keeps_the_local_folder_out_of_git(lab, git):
    git("init", "--quiet", "-b", "main")
    assert lab.ok("setup-git")["gitignore_updated"] and lab.workspace.read(".gitignore") == ".flowkit/\n"
    assert "gitignore_updated" not in lab.ok("setup-git")
    git("add", "--all")
    assert ".flowkit" not in git("ls-files").stdout


def test_the_list_follows_the_instances_only_after_the_setup(lab, git):
    def refreshed():
        kernel = api.Kernel(lab.root, UserPaths.from_environment())
        return kernel.open_state(kernel.open_storage()).refresh_git()

    git("init", "--quiet", "-b", "main")
    lab.ok("disconnect", address="b")
    assert refreshed() == {} and not (lab.root / ".gitattributes").exists() and not (lab.root / ".gitignore").exists()
    lab.ok("setup-git")
    lab.ok("connect", extension="sample", folder="b")
    complete = lab.workspace.read(".gitattributes")
    assert "/b/map.yaml" in complete and refreshed() == {}
    lab.workspace.write(".gitattributes", complete.replace("/b/map.yaml merge=flowkit\n", ""))
    assert refreshed() == {"gitattributes_updated": True} and lab.workspace.read(".gitattributes") == complete


def branches(lab, git, change, *, base=lambda: None):
    """Commit ``change("side")`` on one branch and ``change("main")`` on the other."""
    git("init", "--quiet", "-b", "main")
    lab.workspace.write(".gitignore", ".flowkit/\n")
    base()
    git("add", "--all")
    git("commit", "--quiet", "-m", "base")
    for branch in ("side", "main"):
        git("checkout", "--quiet", *(["-b"] if branch == "side" else []), branch)
        change(branch)
        git("add", "--all")
        git("commit", "--quiet", "-m", branch)


def test_a_merge_without_flowkit_leaves_marks_and_says_so(lab, git, tmp_path, monkeypatch):
    lab.set("works.x", "title=X", "now=One")
    lab.ok("state", instance="a")
    text = lab.workspace.read("a/state/works.yaml")
    branches(lab, git, lambda name: lab.workspace.write("a/state/works.yaml", text.replace("One", name)),
             base=lambda: lab.ok("setup-git"))
    complete, bare = os.environ["PATH"], tmp_path / "bare"
    bare.mkdir()
    for tool in ("git", "sh"):
        (bare / tool).symlink_to(shutil.which(tool))
    monkeypatch.setenv("PATH", str(bare))
    done = git("merge", "side", check=False)
    assert done.returncode == 1 and "UU project/a/state/works.yaml" in git("status", "--porcelain").stdout
    assert "flowkit does not run here\nflowkit did not merge this file" in done.stderr
    merged = lab.workspace.read("a/state/works.yaml")
    assert "<<<<<<< ours\n    now: main\n=======\n    now: side\n>>>>>>> theirs\n" in merged
    assert lab.ok("status")["broken"][0]["reason"]["code"] == "unresolved_merge"
    monkeypatch.setenv("PATH", complete)
    assert "merge_conflict" in git("checkout", "--merge", "--", "project/a/state/works.yaml", check=False).stderr
    assert lab.works()["x"]["now"] == "main" and lab.ok("status")["broken"] == []


@pytest.mark.parametrize("theirs", ["format: 9\n", "works: [\n"])
def test_a_side_that_flowkit_cannot_read_leaves_marks(lab, git, theirs):
    place = "my 'state' [with] \"quotes\""
    lab.workspace.write("a/instance.yaml", f"format: 1\nextension: sample\nplaces: {{state: {json.dumps(place)}}}\n")
    lab.set("works.x", "title=X", "now=One")
    path = f"a/{place}/works.yaml"
    text = lab.workspace.read(path)
    texts = {"main": text.replace("One", "Two"), "side": theirs}
    branches(lab, git, lambda name: lab.workspace.write(path, texts[name]), base=lambda: lab.ok("setup-git"))
    done = git("merge", "side", check=False)
    assert done.returncode == 1 and "git merged it by line" in done.stderr
    [advice_line] = [line for line in done.stderr.splitlines() if "git checkout --merge --" in line]
    assert shlex.split(advice_line.partition("repository: ")[2]) == ["git", "checkout", "--merge", "--", f"project/{path}"]
    assert "<<<<<<< ours" in lab.workspace.read(path) and ">>>>>>> theirs" in lab.workspace.read(path)
    assert theirs in lab.workspace.read(path)


def test_a_merge_that_would_make_a_cycle_keeps_all_three_versions(lab, git, monkeypatch):
    path = "a/state/works.yaml"
    stages = {}

    def base():
        lab.ok("setup-git")
        lab.set("works.x", "title=X")
        lab.set("works.y", "title=Y")
        stages["base"] = lab.workspace.read(path)

    def change(branch):
        if branch == "main":
            lab.set("works.x", "after+=y", "now=From main")
        else:
            lab.set("works.y", "after+=x", "question=From side")
        stages[branch] = lab.workspace.read(path)

    branches(lab, git, change, base=base)
    done = git("merge", "side", check=False)
    assert done.returncode == 1 and "code: work_cycle" in done.stderr and "merged it by line" not in done.stderr
    assert lab.workspace.read(path) == stages["main"]
    assert lab.works()["x"]["after"] == ["y"] and "after" not in lab.works()["y"]
    monkeypatch.chdir(lab.root)
    versions = {}
    for number, name, branch in ((1, "base", "base"), (2, "ours", "main"), (3, "theirs", "side")):
        version = git("show", f":{number}:project/{path}").stdout
        assert version == stages[branch]
        versions[name] = name
        Path(name).write_text(version)
    error = lab.fails("merge-file", "work_cycle", **versions, path=path, take="theirs")
    assert error == {"path": path, "works": ["y", "x", "y"]}
    assert [Path(name).read_text() for name in versions] == [stages["base"], stages["main"], stages["side"]]


def test_an_unusable_gitignore_does_not_stop_the_setup(lab, git):
    git("init", "--quiet", "-b", "main")
    (lab.workspace.root / ".gitignore").write_bytes("# Übrig\n".encode("latin-1"))
    done = lab.ok("setup-git")
    assert done["gitignore_problem"]["code"] == "invalid_utf8" and done["files"]


def advice(problem: dict, before: str) -> list[str]:
    """Return the command that a message gives after some words."""
    return shlex.split(problem["message"].partition(before)[2])


def test_an_unfinished_merge_of_flowkit_yaml_is_finished_as_the_message_says(lab, git, project):
    branches(lab, git, lambda name: lab.ok("connect", extension="sample", folder=f"new {name}", name=name))
    assert git("merge", "side", check=False).returncode == 1
    problem = project.fails("status", "unresolved_merge")
    finish_by_hand(lab, git, "flowkit.yaml", problem)
    assert {"main", "side"} <= set(project.addresses().values())


def test_an_unfinished_merge_of_instance_yaml_is_finished_as_the_message_says(lab, git, project):
    lab.ok("connect", extension="sample", folder="my notes", name="c")
    path = "my notes/instance.yaml"
    text = lab.workspace.read(path)
    fields = {"side": "rules: X\n", "main": "description: X\n"}
    branches(lab, git, lambda name: lab.workspace.write(path, text + fields[name]))
    assert git("merge", "side", check=False).returncode == 1
    [broken] = project.status()["broken"]
    finish_by_hand(lab, git, path, broken["reason"])
    assert project.status()["broken"] == []


def finish_by_hand(lab, git, path, problem):
    """Delete the marks and run the command of the message in the project folder."""
    assert "setup-git" not in problem["message"] and "merge-file" not in problem["message"]
    lines = lab.workspace.read(path).splitlines(keepends=True)
    lab.workspace.write(path, "".join(
        line for line in lines if not line.startswith(("<<<<<<<", "|||||||", "=======", ">>>>>>>"))))
    command = advice(problem, "and then run: ")
    assert command == ["git", "add", path]
    git("-C", "project", *command[1:])
    git("commit", "--quiet", "-m", "merged")


def test_both_ways_to_finish_the_merge_of_a_state_file_work(lab, git, monkeypatch):
    lab.workspace.write("b/instance.yaml", "format: 1\nextension: sample\nplaces: {state: my state}\n")
    lab.set("works.x", "title=X", "now=One", instance="b")
    path = "b/my state/works.yaml"
    text = lab.workspace.read(path)
    branches(lab, git, lambda name: lab.workspace.write(path, text.replace("One", name)))
    git("merge", "side", check=False)
    [broken] = lab.ok("status")["broken"]
    message = broken["reason"]["message"]
    monkeypatch.chdir(lab.root)
    assert advice(broken["reason"], "merge-file ")[:4] == ["<base>", "<ours>", "<theirs>", path]
    assert "git show :1:./'b/my state/works.yaml'" in message
    names = ("base", "ours", "theirs")
    for number, name in enumerate(names, 1):
        Path(name).write_text(git("-C", "project", "show", f":{number}:./{path}").stdout)
    lab.fails("merge-file", "merge_conflict", **{name: name for name in names}, path=path)
    assert "now: main" in Path("ours").read_text()
    lab.ok("setup-git")
    command = advice(broken["reason"], "setup-git and then: ")[:5]
    assert command[:4] == ["git", "checkout", "--merge", "--"]
    git("-C", "project", "checkout", "--merge", "--", command[4].removesuffix("."), check=False)
    assert "now: main" in lab.workspace.read(path) and lab.ok("status")["broken"] == []
