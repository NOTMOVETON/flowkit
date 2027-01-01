"""Run the examples of the documentation and check its links.

A comment in front of a code block says what happens to it:

``<!-- run -->``         the block is run by bash in the folder where the block before it ended
``<!-- run: fails -->``  the same, but its last command has to fail
``<!-- output -->``      the block was printed by the last run; a line ``...`` stands for lines left out
``<!-- file: PATH -->``  the block is written to this file, relative to the current folder

A comment that begins with a line ``<!-- setup`` holds commands themselves. They are run like a block, and
readers do not see them: they prepare what a reference takes for granted.

Every document gets a home folder and a FlowKit home of its own. ``flowkit`` runs the CLI of this
repository; a person's answer to a question of a command is given for them.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Iterator
from urllib.parse import unquote

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]
NOTES = sorted((REPOSITORY / "docs").rglob("*.md"))
DOCUMENTS = [REPOSITORY / name for name in ("README.md", "AGENTS.md", "examples/extensions/README.md",
                                            "flowkit/extensions/authoring/README.md")] + NOTES
WITH_EXAMPLES = [path for path in DOCUMENTS if re.search(r"^<!-- run", path.read_text(encoding="utf-8"), re.MULTILINE)]

_BLOCK = re.compile(r"^<!-- (?P<kind>run|output|file)(?:: (?P<argument>.+?))? -->\n```\w*\n(?P<text>.*?)^```$",
                    re.MULTILINE | re.DOTALL)
_SETUP = re.compile(r"^<!-- setup\n(?P<text>.*?)^-->$", re.MULTILINE | re.DOTALL)
_FENCED = re.compile(r"^(?P<fence>```+)\w*\n.*?^(?P=fence)$", re.MULTILINE | re.DOTALL)
_LINK = re.compile(r"(?<!!)\[[^\]]*\]\((?:<(?P<angled>[^>]+)>|(?P<plain>[^)\s]+))\)")
_VARYING = ((re.compile(r"\d{4}-\d{2}-\d{2}"), "<date>"), (re.compile(r"\b[0-9a-f]{64}\b"), "<digest>"))
_GAP = "..."

# Agents are given no way to answer for a person. The examples do it here, and show what a terminal shows.
_PROGRAM = '''#!{python}{python_option}
import sys
{bootstrap}sys.path.insert(0, {repository!r})
from flowkit.kernel import api
from flowkit.adapters.cli import main

dispatch = api.dispatch

def agreed(text):
    print(text + "\\n\\nType yes to go on: yes")
    return True

api.dispatch = lambda command, args, **options: dispatch(command, args, **{{**options, "human": True, "confirm": agreed}})
raise SystemExit(main())
'''
_FAST_BOOTSTRAP = '''if sys.flags.no_site:
    sys.path[0] = {helpers!r}
    from _example_cli import launch
    launch()
'''


def _program(fast: bool = False) -> str:
    return _PROGRAM.format(
        python=sys.executable, repository=str(REPOSITORY), python_option=" -S" if fast else "",
        bootstrap=_FAST_BOOTSTRAP.format(helpers=str(Path(__file__).parent)) if fast else "",
    )


@pytest.fixture(scope="session")
def cli_worker(tmp_path_factory: pytest.TempPathFactory) -> Iterator[int | None]:
    """Optionally share preloaded CLI imports across the example tests."""
    if os.environ.get("FLOWKIT_FAST_DOCS") == "1":
        from _example_cli import worker

        with worker(tmp_path_factory.mktemp("docs-worker"), REPOSITORY, _program()) as descriptor:
            yield descriptor
    else:
        yield None


@dataclass(frozen=True)
class Block:
    """A marked block of a document."""

    kind: str
    argument: str | None
    text: str
    line: int


def blocks(document: Path) -> list[Block]:
    """Return the marked blocks of a document in order."""
    text = document.read_text(encoding="utf-8")
    found = [(match.start(), match["kind"], match["argument"], match["text"]) for match in _BLOCK.finditer(text)]
    found += [(match.start(), "run", None, match["text"]) for match in _SETUP.finditer(text)]
    return [Block(kind, argument, body, text.count("\n", 0, start) + 1)
            for start, kind, argument, body in sorted(found, key=lambda item: item[0])]


class Reader:
    """Somebody who follows a document from its first example to the last."""

    def __init__(self, folder: Path, worker_descriptor: int | None = None) -> None:
        self.home = folder / "home"
        programs = folder / "bin"
        shutil.copytree(REPOSITORY / "examples" / "extensions", self.home / "flowkit" / "examples" / "extensions")
        programs.mkdir()
        program = programs / "flowkit"
        program.write_text(_program(fast=worker_descriptor is not None), encoding="utf-8")
        program.chmod(0o755)
        self.environ = {
            "PATH": f"{programs}{os.pathsep}{os.environ['PATH']}", "LANG": "C.UTF-8", "HOME": str(self.home),
            "FLOWKIT_HOME": str(folder / "flowkit-home"), "FLOWKIT_SESSION": "reader", "GIT_CONFIG_NOSYSTEM": "1",
            **{f"GIT_{role}_{what}": value for role in ("AUTHOR", "COMMITTER")
               for what, value in (("NAME", "Reader"), ("EMAIL", "reader@example.org"))}}
        self.pass_fds = ()
        if worker_descriptor is not None:
            from _example_cli import WORKER_FD

            self.environ[WORKER_FD] = f"{worker_descriptor}:{os.getsid(0)}"
            self.pass_fds = (worker_descriptor,)
        self.folder = self.home
        self.printed: list[str] = []
        self._place = folder / "place"

    def run(self, block: Block) -> None:
        """Run a block and remember what it printed and where it ended."""
        script = f"set -e\ntrap 'pwd > \"{self._place}\"' EXIT\n{block.text}"
        done = subprocess.run(["bash", "-c", script], cwd=self.folder, env=self.environ, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120, check=False,
                              pass_fds=self.pass_fds)
        assert (done.returncode != 0) == (block.argument == "fails"), f"line {block.line}: {done.stdout}"
        self.folder = Path(self._place.read_text(encoding="utf-8").strip())
        self.printed = self._plain(done.stdout)

    def write(self, block: Block) -> None:
        """Write a file as the document shows it."""
        target = self.folder / str(block.argument)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(block.text, encoding="utf-8")

    def compare(self, block: Block) -> None:
        """Find the shown lines in what was printed, without holes other than those marked."""
        position, anywhere = 0, True
        for line in self._plain(block.text):
            if line.strip() == _GAP:
                anywhere = True
                continue
            rest = self.printed[position:] if anywhere else self.printed[position:position + 1]
            assert line in rest, f"line {block.line} shows {line!r}, printed was:\n" + "\n".join(self.printed)
            position, anywhere = position + rest.index(line) + 1, False

    def _plain(self, text: str) -> list[str]:
        text = text.replace(str(self.home), "/home/you")
        for pattern, name in _VARYING:
            text = pattern.sub(name, text)
        return [line.rstrip() for line in text.splitlines()]


def _name(path: Path) -> str:
    return path.relative_to(REPOSITORY).as_posix()


@pytest.mark.parametrize("document", WITH_EXAMPLES, ids=_name)
def test_examples_give_what_is_shown(document: Path, tmp_path: Path, cli_worker: int | None) -> None:
    """Check all the marked blocks with the same shell and CLI as the reader."""
    examples = blocks(document)
    # Some examples read or change the launcher's interpreter and repository lines.
    inspects_program = any("command -v flowkit" in block.text for block in examples if block.kind == "run")
    reader = Reader(tmp_path, None if inspects_program else cli_worker)
    steps = {"run": reader.run, "output": reader.compare, "file": reader.write}
    for block in examples:
        steps[block.kind](block)


def test_preloaded_cli_preserves_shell_calls(tmp_path: Path) -> None:
    """Exercise parallel requests, all three streams, the cwd, env and a cold nested invocation."""
    from _example_cli import worker

    # A worker-only marker also shows that a successful command did not take the cold path.
    program = 'import sys\nprint("preloaded", file=sys.stderr)\n' + _program()
    folder = tmp_path / "worker"
    folder.mkdir()
    with worker(folder, REPOSITORY, program) as descriptor:
        reader = Reader(tmp_path / "reader", descriptor)
        reader.environ["EXAMPLE_PYTHON"] = sys.executable
        reader.run(Block("run", None, r"""
mkdir trial && cd trial
flowkit init --description "Private trial" > init.txt
printf '%s\n' '{"jsonrpc":"2.0","id":9,"method":"ping"}' | flowkit mcp > answer.json &
mcp=$!
FLOWKIT_HOME="$PWD/alternate" flowkit config --json > configuration.json &
config=$!
wait "$mcp"
wait "$config"
grep -q '"id": 9' answer.json
grep -q 'alternate' configuration.json
flowkit status --json > direct.json 2> direct.err
"$EXAMPLE_PYTHON" -c 'import subprocess; subprocess.run(["flowkit", "status", "--json"], check=True)' \
    > nested.json 2> nested.err
cmp direct.json nested.json
grep -qx preloaded direct.err
test ! -s nested.err
code=0
flowkit help missing > failed.out 2> failed.err || code=$?
test "$code" -eq 2
test ! -s failed.out
grep -q "there is no command 'missing'" failed.err
""", 1))
        assert reader.folder == reader.home / "trial"


def test_the_guides_have_examples():
    assert {"README.md", "docs/scenarios/start-project.md"} <= {_name(path) for path in WITH_EXAMPLES}


@pytest.mark.parametrize("document", DOCUMENTS, ids=_name)
def test_every_mark_belongs_to_a_block(document):
    text = document.read_text(encoding="utf-8")
    assert len(re.findall(r"^<!-- (?:run|output|file|setup)\b", text, re.MULTILINE)) == len(blocks(document))


def _anchor(heading: str) -> str:
    """Return the anchor that GitHub gives a heading."""
    plain = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).strip().lower()
    return re.sub(r"[^\w\- ]", "", plain).replace(" ", "-")


def _anchors(document: Path) -> set[str]:
    text = _FENCED.sub("", document.read_text(encoding="utf-8"))
    return {_anchor(heading) for heading in re.findall(r"^#+ (.+)$", text, re.MULTILINE)}


@pytest.mark.parametrize("document", DOCUMENTS, ids=_name)
def test_relative_links_lead_somewhere(document):
    text = _FENCED.sub("", document.read_text(encoding="utf-8"))
    broken = []
    for match in _LINK.finditer(re.sub(r"`[^`\n]*`", "", text)):
        link = match["angled"] or match["plain"]
        if re.match(r"[a-z][a-z0-9+.-]*:", link):
            continue
        path, _, anchor = unquote(link).partition("#")
        target = (document.parent / path).resolve() if path else document
        if not target.exists() or (anchor and target.suffix == ".md" and anchor not in _anchors(target)):
            broken.append(link)
    assert not broken


def _linked(document: Path) -> set[Path]:
    text = _FENCED.sub("", document.read_text(encoding="utf-8"))
    links = (unquote(match["angled"] or match["plain"]).partition("#")[0] for match in _LINK.finditer(text))
    return {(document.parent / link).resolve() for link in links if link and ":" not in link}


def test_the_index_lists_every_note():
    index = REPOSITORY / "docs" / "index.md"
    known = _linked(index) | _linked(index.parent / "reference" / "commands" / "index.md") | {index}
    assert [_name(path) for path in NOTES if path not in known] == []


@pytest.mark.parametrize("note", NOTES, ids=_name)
def test_the_title_of_a_note_is_a_question(note):
    first = note.read_text(encoding="utf-8").partition("\n")[0]
    assert first.startswith("# ") and first.endswith("?")
