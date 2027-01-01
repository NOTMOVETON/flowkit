import getpass
import io
import json
import os
import pty
import shutil
import subprocess
import sys
import warnings

import pytest

from adapter_support import REPOSITORY, hook
from flowkit.adapters.claude.host import TOOL_PREFIX
from flowkit.adapters.cli import consent, main, session
from flowkit.adapters.cli.parser import COMMAND, build_parser, common_first
from flowkit.adapters.cli.progress import show_progress
from flowkit.kernel import api


@pytest.fixture
def run(space, capsys):
    """Run a command in the project; return the exit code, stdout and stderr."""
    def call(*argv, session="s1"):
        code = main(["--root", str(space.root), *(["--session", session] if session else []), *argv])
        captured = capsys.readouterr()
        return code, captured.out, captured.err
    return call


def sit_at_terminal(monkeypatch, *, output=True, answer="yes"):
    """Pretend that a person sits at a terminal; return the list of what they were shown."""
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: output, raising=False)
    shown = []

    class Screen(io.StringIO):
        def close(self):
            shown.append(self.getvalue())
            super().close()
    monkeypatch.setattr(consent, "open_terminal",
                        lambda mode: Screen() if mode == "w" else io.StringIO(answer + "\n"))
    return shown


def _sample(schema):
    if "enum" in schema:
        return schema["enum"][0]
    return {"integer": "1", "number": "1", "object": "{a: 1}", "array": "x=1"}.get(schema.get("type"), "x")


@pytest.mark.parametrize("command", api.COMMANDS, ids=lambda command: command.name)
def test_every_command_is_reachable(command):
    parser, single = build_parser()
    assert command.name in single
    properties = command.arguments["properties"]
    argv = [command.name, *(_sample(properties[name]) for name in command.positional)]
    for name in properties.keys() - set(command.positional):
        argv += ["--" + name.replace("_", "-"), *([] if properties[name].get("type") == "boolean"
                                                  else [_sample(properties[name])])]
    argv += ["--root", "/r", "--json"]
    options = vars(parser.parse_args(argv))
    assert options.pop(COMMAND) == command.name and str(options.pop("root")) == "/r" and options.pop("json") is True
    options.pop("session")
    assert set(options) == set(properties)


def test_common_options_stand_on_either_side(run, space, capsys, tmp_path):
    assert main(["status", "--root", str(space.root), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["root"] == str(space.root)
    assert main(["--root", str(space.root), "--json", "status"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_common_options_stand_anywhere(run, space, capsys):
    root = str(space.root)
    for argv in (["read", "--session", "k", "notes", "--root", root, "a", "--json"],
                 ["read", "notes", f"--root={root}", "--json", "a", "--session=k"]):
        space.write("notes/a.md", "Text")
        api.dispatch("register", {"instance": "notes", "paths": ["a.md"]}, session="s", root=space.root)
        assert main(argv) == 0
        assert json.loads(capsys.readouterr().out)["ok"] is True
    assert common_first(["set", "x", "--", "--json"]) == ["set", "x", "--", "--json"]
    with pytest.raises(SystemExit):
        main(["status", "--session"])


def test_an_optional_word_may_follow_an_option():
    parser, _ = build_parser()
    for argv in (["state", "n", "--session", "s", "x"], ["state", "--limit", "5", "n", "x"],
                 ["state", "n", "--limit", "5", "x"], ["state", "n", "x"]):
        given = vars(parser.parse_args(argv))
        assert (given["instance"], given["target"]) == ("n", "x"), argv
    assert "target" not in vars(parser.parse_args(["state", "n", "--limit", "5"]))


def test_help_brackets_what_may_be_left_out(run):
    shown = run("help", "set")[1]
    assert "usage: flowkit set [options] INSTANCE TARGET [CHANGES ...]" in shown
    assert "Needed unless the record is removed" in " ".join(shown.split())


def test_feedback_help_accepts_spaced_and_dotted_names(run):
    help_text = run("help", "feedback", "add")[1]
    assert "usage: flowkit feedback add" in help_text
    assert all(f"--{name}" in help_text for name in ("words", "expected", "actual", "files"))
    assert run("help", "feedback.add")[1] == help_text
    group_help = run("help", "feedback")[1]
    assert all(name in group_help for name in ("add", "list", "show", "close", "report"))


def test_an_optional_list_may_follow_an_option():
    parser, _ = build_parser()
    given = vars(parser.parse_args(["set", "notes", "works.x", "--session", "s", "title=X", "now=Y"]))
    assert given["changes"] == ["title=X", "now=Y"]
    assert "changes" not in vars(parser.parse_args(["set", "notes", "queue.x", "--remove"]))


def test_natural_forms(run, space):
    space.write("notes/a.md", "a")
    space.write("notes/b.md", "b")
    assert run("register", "notes", "a.md", "b.md")[0] == 0
    assert run("describe", "notes", "a", "--about", "The first")[0] == 0
    assert run("link", "notes", "a", "based_on", "b")[0] == 0
    assert "about: The first" in run("read", "notes", "a")[1]
    code, _, errors = run("set", "notes", "works.plan", "title=Plan the work", "open+=What first?")
    assert code == 0 or "unknown_part" in errors  # Core itself may keep no works.


def test_open_is_acknowledged_after_printing(run):
    code, first, _ = run("open", "notes")
    assert code == 0 and first.startswith("# Working with FlowKit")
    assert "# Working with FlowKit" not in run("open", "notes")[1]
    assert "# Working with FlowKit" in run("open", "notes", session="s2")[1]
    assert "# Working with FlowKit" not in json.loads(run("open", "notes", "--json")[1])["text"]


def test_the_session_comes_from_the_environment(run, monkeypatch):
    monkeypatch.setenv("FLOWKIT_SESSION", "from-environment")
    assert "# Working with FlowKit" in run("open", session=None)[1]
    assert "# Working with FlowKit" not in run("open", "notes", session="from-environment")[1]
    assert "# Working with FlowKit" in run("open", session="given")[1]
    code, _, errors = run("open", session="not valid")
    assert code == 1 and "invalid_session" in errors


def test_the_shell_of_a_claude_session_has_the_key_of_its_tools(run, space, services, monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "s9")
    call = {"session_id": "s9", "cwd": str(space.root), "hook_event_name": "PreToolUse",
            "tool_name": f"{TOOL_PREFIX}flowkit_open", "tool_input": {}}
    key = hook("claude", services, call)[0]["hookSpecificOutput"]["updatedInput"]["_session"]
    code, first, errors = run("open", session=None)
    assert code == 0 and "# Working with FlowKit" in first and errors == ""
    assert "# Working with FlowKit" not in run("open", "notes", session=key)[1]
    # A key that was given wins over the one of the environment.
    assert "# Working with FlowKit" in run("open", session="given")[1]
    monkeypatch.setenv("FLOWKIT_SESSION", "from-environment")
    assert "# Working with FlowKit" in run("open", session=None)[1]


def test_the_shell_of_a_codex_thread_uses_the_same_session_as_its_hook(run, space, services, monkeypatch):
    """The thread id from the shell matches the one Codex submitted to the startup hook."""
    event = {"session_id": "thr_9", "cwd": str(space.root), "hook_event_name": "SessionStart", "source": "startup"}
    _, errors, code = hook("codex", services, event)
    assert (errors, code) == ("", 0)
    monkeypatch.setenv("CODEX_THREAD_ID", "thr_9")
    assert "# Working with FlowKit" not in run("open", "notes", session=None)[1]
    monkeypatch.setenv("CODEX_THREAD_ID", "thr_10")
    assert "# Working with FlowKit" in run("open", "notes", session=None)[1]
    monkeypatch.setenv("FLOWKIT_SESSION", "another")
    assert "# Working with FlowKit" in run("open", "notes", session=None)[1]
    assert "# Working with FlowKit" not in run("open", "notes", session="another")[1]


@pytest.mark.parametrize(("host", "variable"), [("claude", "CLAUDE_CODE_SESSION_ID"), ("codex", "CODEX_THREAD_ID")])
def test_feedback_from_a_shell_passes_bound_session_details(run, space, services, host, variable, monkeypatch, tmp_path):
    transcript = str(tmp_path / "host recordings/session.jsonl")
    plugin_version = "12.3.4"
    event = {"session_id": "conversation", "cwd": str(space.root), "hook_event_name": "SessionStart",
             "source": "startup", "transcript_path": transcript}
    with monkeypatch.context() as startup:
        startup.setenv("FLOWKIT_PLUGIN_VERSION", plugin_version)
        assert hook(host, services, event)[2] == 0
    monkeypatch.setenv(variable, "conversation")
    space.write("notes/example.md", "Example evidence")
    argv = ["flowkit", "--words", "Exact words", "--expected", "First", "--actual", "Second",
            "--instance", "notes", "--skill", "initialize", "--cause", "Text", "--files", "notes/example.md"]
    code, out, error = run("feedback", "--json", "add", *argv, session=None)
    assert (code, error) == (0, "")
    recorded = json.loads(out)
    assert recorded["target"] == "flowkit" and recorded["text"] == f"#{recorded['id']} · flowkit"
    code, out, error = run("feedback", "show", recorded["id"], "--json")
    assert (code, error) == (0, "")
    record = json.loads(out)
    assert record["session"] == {"key": f"{host}:conversation", "host": host, "id": "conversation",
                                 "plugin_version": plugin_version, "transcript_path": transcript}
    assert (record["words"], record["expected"], record["actual"], record["cause"]) == (
        "Exact words", "First", "Second", "Text")
    assert (record["instance"], record["skill"], record["files"][0]["path"]) == (
        "notes", "initialize", "notes/example.md")
    code, out, error = run("feedback.add", *argv, session=None)
    assert (code, error) == (0, "") and out.count("\n") == 1 and out.endswith(" · flowkit\n")


def test_feedback_add_requires_an_approved_project(run, space):
    space.ok("revoke")
    code, out, error = run("feedback", "add", "flowkit", "--words", "Words", "--expected", "First", "--actual", "Second")
    assert (code, out) == (1, "") and "project_not_approved" in error


def test_without_a_key_commands_outside_a_terminal_share_one(run, monkeypatch):
    monkeypatch.setattr(session, "_has_terminal", lambda: False)
    monkeypatch.setenv("FLOWKIT_SESSION", "")
    code, first, errors = run("open", session=None)
    assert code == 0 and "# Working with FlowKit" in first and "Pass --session KEY" in errors
    assert "# Working with FlowKit" not in run("open", "notes", session=None)[1]
    assert run("open", session="own")[2] == ""
    monkeypatch.setattr(session, "_has_terminal", lambda: True)
    code, first, errors = run("open", session=None)  # a terminal is another conversation
    assert code == 0 and "# Working with FlowKit" in first and errors == ""


def test_a_key_belongs_to_one_terminal():
    """Two commands of one terminal have the same key, those of another terminal another one."""
    show = "from flowkit.adapters.cli.session import default_key as key; print(key(), flush=True)"
    script = f"{sys.executable} -c '{show}' </dev/null; {sys.executable} -c '{show}' | cat"
    environ = {**os.environ, "PYTHONPATH": str(REPOSITORY)}

    def in_terminal():
        process, terminal = pty.fork()
        if process == 0:
            os.execve("/bin/sh", ["sh", "-c", script], environ)
        data = b""
        try:
            while chunk := os.read(terminal, 1000):
                data += chunk
        except OSError:  # Linux reports the end of a terminal this way.
            pass
        os.close(terminal)
        assert os.waitpid(process, 0)[1] == 0
        return data.decode().split()
    first, second = in_terminal(), in_terminal()
    assert len(first) == len(second) == 2 and len({*first, *second}) == 2 and first[0] == first[1]
    assert all(key.startswith("terminal:") for key in first)
    alone = subprocess.run([sys.executable, "-c", show], env=environ, capture_output=True, text=True, timeout=30,
                           start_new_session=True)
    assert alone.stdout.strip() == f"user:{os.getuid()}"


def test_errors(run):
    code, out, errors = run("map", "nowhere")
    assert (code, out) == (1, "") and "code: unknown_instance" in errors and "message: " in errors
    with pytest.raises(SystemExit) as stopped:
        run("no-such-command")
    assert stopped.value.code == 2


def test_only_a_person_in_a_terminal_approves(run, space, monkeypatch, tmp_path):
    shown = sit_at_terminal(monkeypatch)
    outside = tmp_path / "shared"
    outside.mkdir()
    assert run("allow-path", str(outside))[0] == 0
    assert f"project: {space.root}\n  path: {outside}\n" in shown[-1] and 'Type yes to go on: ' in shown[-1]
    assert run("allow")[0] == 0
    assert "notes (notes), core@" in shown[-1]
    run("config", "search.http.url", "https://example.org/embed")
    assert "external service" not in shown[-1]
    run("config", "search.external", "true")
    assert "external service" in shown[-1] and "service: https://example.org/embed" in shown[-1]
    assert "text of your notes" in shown[-1] and "True" not in shown[-1]
    run("config", "search.external", "false")
    assert "external service" not in shown[-1] and "Stop search from sending" in shown[-1]
    sit_at_terminal(monkeypatch, output=False)
    for argv in (["allow"], ["revoke"], ["allow-path", str(outside)], ["install", str(outside)], ["config"]):
        code, out, errors = run(*argv)
        assert (code, out) == (1, "") and "human_required" in errors


HUMAN = [command for command in api.COMMANDS if command.audience == "human"]


@pytest.mark.parametrize("command", HUMAN, ids=lambda command: command.name)
@pytest.mark.parametrize("terminal", [None, "input", "output"])
def test_no_command_for_a_person_runs_without_a_terminal(run, space, monkeypatch, command, terminal):
    if terminal:
        monkeypatch.setattr(getattr(sys, "stdin" if terminal == "input" else "stdout"), "isatty", lambda: True,
                            raising=False)
    properties = command.arguments["properties"]
    argv = [command.name]
    for name in [*command.positional, *(set(command.arguments["required"]) - set(command.positional))]:
        argv += [_sample(properties[name])] if name in command.positional else [
            "--" + name.replace("_", "-"), _sample(properties[name])]
    before = _snapshot(space.root)
    code, out, errors = run(*argv)
    assert (code, out) == (1, "") and "human_required" in errors and _snapshot(space.root) == before


def test_external_search_is_switched_on_by_a_person_only(run):
    assert "config" in {command.name for command in HUMAN}
    code, out, errors = run("config", "search.external", "true")
    assert (code, out) == (1, "") and "human_required" in errors
    assert not api.UserPaths.from_environment().config_file.exists()


def _snapshot(folder):
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file() and ".flowkit" not in path.parts}


@pytest.mark.parametrize("answer", ["", "no", "y", "Yes, no"])
def test_nothing_is_allowed_without_the_word(run, space, monkeypatch, tmp_path, answer):
    outside = tmp_path / "shared"
    outside.mkdir()
    sit_at_terminal(monkeypatch, answer=answer)
    code, out, errors = run("allow-path", str(outside))
    assert (code, out) == (1, "") and "not_confirmed" in errors
    assert not api.Kernel(space.root, api.UserPaths.from_environment()).approvals.path_allowed(space.root, outside)


def test_the_answer_comes_from_the_terminal(space, tmp_path):
    """In a real terminal: the text is shown first, and only the typed word goes on."""
    outside = tmp_path / "shared"
    outside.mkdir()
    environ = {**os.environ, "PYTHONPATH": str(REPOSITORY)}
    argv = [sys.executable, "-m", "flowkit.adapters.cli", "--root", str(space.root), "allow-path", str(outside)]
    for word, allowed in (("no", False), ("yes", True)):
        process, terminal = pty.fork()
        if process == 0:
            os.execve(sys.executable, argv, environ)
        data = b""
        while b"to go on: " not in data:
            data += os.read(terminal, 1000)
        kernel = api.Kernel(space.root, api.UserPaths.from_environment())
        assert str(outside).encode() in data and not kernel.approvals.path_allowed(space.root, outside)
        os.write(terminal, word.encode() + b"\n")
        try:
            while os.read(terminal, 1000):
                pass
        except OSError:  # Linux reports the end of a terminal this way.
            pass
        os.close(terminal)
        assert os.waitstatus_to_exitcode(os.waitpid(process, 0)[1]) == (0 if allowed else 1)
        assert kernel.approvals.path_allowed(space.root, outside) == allowed


def test_a_secret_is_typed_without_being_shown(space):
    environ = {**os.environ, "PYTHONPATH": str(REPOSITORY)}
    argv = [sys.executable, "-m", "flowkit.adapters.cli", "--root", str(space.root), "set-secret", "service/key"]
    process, terminal = pty.fork()
    if process == 0:
        os.execve(sys.executable, argv, environ)
    data = b""
    for question, answer in ((b"to go on: ", b"yes\n"), (b"Value of service/key: ", b"fake-typed-1\n")):
        while question not in data:
            data += os.read(terminal, 1000)
        os.write(terminal, answer)
    try:
        while piece := os.read(terminal, 1000):
            data += piece
    except OSError:  # Linux reports the end of a terminal this way.
        pass
    os.close(terminal)
    assert os.waitstatus_to_exitcode(os.waitpid(process, 0)[1]) == 0
    assert (space.root / ".secrets/service/key").read_text() == "fake-typed-1" and b"fake-typed-1" not in data


def test_a_terminal_that_shows_what_is_typed_is_refused(monkeypatch):
    def warned(prompt):
        warnings.warn("Can not control echo on the terminal.", getpass.GetPassWarning, stacklevel=1)
    monkeypatch.setattr(getpass, "getpass", warned)
    with pytest.raises(api.KernelError) as error:
        consent.entered("Value: ")
    assert error.value.code == "human_required"


def test_code_is_listed_before_it_is_approved(run, monkeypatch, tmp_path):
    shown = sit_at_terminal(monkeypatch)
    folder = tmp_path / "sample"
    (folder / "scripts").mkdir(parents=True)
    (folder / "extension.yaml").write_text(
        "format: 2\nid: sample\nversion: 1.0.0\ndescription: A sample\n"
        "skills: {go: {description: Go, instructions: go.md}}\n"
        "operations: {record: {description: Save a source, inputs: in.yaml, outputs: in.yaml, "
        "handler: scripts/r.py}}\n")
    (folder / "go.md").write_text("Go\n")
    (folder / "in.yaml").write_text("required: [name]\nproperties: {name: A name}\n")
    (folder / "scripts/r.py").write_text("print('{}')\n")
    assert run("install", str(folder))[0] == 0
    assert f"extension: sample@1.0.0\n  description: A sample\n  source: {folder}\n  digest: " in shown[-1]
    assert "    record (scripts/r.py): Save a source" in shown[-1]


def test_help(run):
    code, out, _ = run("help")
    assert code == 0 and all(f"    {name} " in out for name in ("open", "register", "mcp", "hook"))
    out = run("help", "register")[1]
    assert "FLOWKIT_SESSION" in run("help")[1] and "one terminal window share one" in " ".join(run("help")[1].split())
    assert "usage: flowkit register" in out
    assert "Register your new or edited files, or all in a folder, in the map." in out
    # Whoever passes the common options with every command may do so here as well.
    assert run("help", "register", "--session", "s", "--json")[1] == run("help", "--root", "/r", "register")[1] == out
    with pytest.raises(SystemExit):
        run("help", "nothing")


def test_hook_and_program_entry(space):
    environ = {**os.environ, "PYTHONPATH": str(REPOSITORY)}

    def program(*argv, text=""):
        return subprocess.run([sys.executable, "-m", "flowkit.adapters.cli", *argv], input=text, env=environ,
                              capture_output=True, text=True, timeout=30)
    payload = {"session_id": "s", "cwd": str(space.root), "hook_event_name": "SessionStart", "source": "startup"}
    done = program("hook", "claude", text=json.dumps(payload))
    assert done.returncode == 0 and "`flowkit_<command>`" in json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"]
    assert program("hook", "codex", text="nonsense").returncode == 1
    assert program("hook", "unknown").returncode == 2
    assert program("--version").stdout.startswith("FlowKit ")


def test_an_unusable_home_is_reported(monkeypatch, capsys):
    monkeypatch.setenv("FLOWKIT_HOME", "relative")
    assert main(["mcp"]) == 1
    assert "absolute" in capsys.readouterr().err


@pytest.mark.parametrize(("words", "expected"), [
    (["motor"], {"query": "motor"}), (["notes", "motor"], {"instance": "notes", "query": "motor"}),
    (["--limit", "5", "motor"], {"query": "motor", "limit": 5}),
    (["--limit", "5", "notes", "motor"], {"instance": "notes", "query": "motor", "limit": 5}),
    (["notes", "--limit", "5", "motor"], {"instance": "notes", "query": "motor", "limit": 5}),
    (["motor", "--in", "notes"], {"query": "motor", "in": "notes"}),
])
def test_search_takes_the_query_alone(words, expected):
    parser, _ = build_parser()
    options = vars(parser.parse_args(["search", *words]))
    common = (COMMAND, "root", "session", "json")
    assert {name: value for name, value in options.items() if name not in common} == expected


def test_search_needs_a_query(run, capsys):
    with pytest.raises(SystemExit):
        run("search", "--limit", "5")
    assert "the following arguments are required: QUERY" in capsys.readouterr().err
    assert "[INSTANCE] QUERY" in run("help", "search")[1]


def test_other_formulations_are_given_one_by_one_or_together():
    parser, _ = build_parser()
    for words in (["--also", "one", "--also", "two"], ["--also", "one", "two"]):
        found = vars(parser.parse_args(["search", "a", "question", *words]))
        assert (found["query"], found["also"]) == ("question", ["one", "two"])


def test_progress_is_shown_on_one_line(capsys):
    show_progress(4, 40, 300.0)
    show_progress(20, 40, 12.4)
    show_progress(40, 40, 0.0)
    lines = capsys.readouterr().err
    assert lines.count("\n") == 1 == lines.count("40 of 40 parts of notes.")
    assert "4 of 40 parts of notes, about 5 min left. Ctrl+C stops it" in lines and "about 12 s left" in lines


def test_the_whole_project_is_searched_without_an_instance(run, space):
    space.write("notes/n.md", "задержка")
    space.ok("register", instance="notes", paths=["."])
    code, out, _ = run("search", "задержки")
    assert code == 0 and "ref: notes:n" in out


def test_a_program_runs_in_the_terminal_and_its_exit_code_comes_through(run, space, monkeypatch, tmp_path):
    folder = tmp_path / "sample"
    folder.mkdir()
    (folder / "extension.yaml").write_text(
        "format: 2\nid: sample\nversion: 1.0.0\ndescription: A sample\n"
        "skills: {go: {description: Go, instructions: go.md}}\n"
        "programs: {say: {description: Repeat words, run: [python3, say.py]}}\n")
    (folder / "go.md").write_text("Go\n")
    (folder / "say.py").write_text("import sys\nopen('said', 'w').write(str(sys.argv[1:]))\n"
                                   "raise SystemExit(len(sys.argv))\n")
    space.ok("install", source=str(folder))
    space.ok("connect", extension="sample", folder="s")
    assert run("run", "s", "say", "--", "--root", "elsewhere", "--json") == (4, "", "")
    assert (space.root / "s/said").read_text() == "['--root', 'elsewhere', '--json']"
    sit_at_terminal(monkeypatch)
    assert run("run", "s", "say", "--", "--port", "1") == (3, "", "")
    assert (space.root / "s/said").read_text() == "['--port', '1']"
    assert run("run", "s", "say")[0] == 1
    code, out, _ = run("--json", "run", "s", "say", "--", "x")
    assert code == 2 and json.loads(out)["exit_code"] == 2


def test_connect_on_install_and_plan_a_switch(run, monkeypatch, tmp_path):
    shown = sit_at_terminal(monkeypatch)
    folder = shutil.copytree(REPOSITORY / "examples/extensions/minimal", tmp_path / "source")
    code, out, _ = run("install", str(folder), "--connect", "lab", "--name", "study", "--description", "Demo", "--json")
    assert code == 0 and json.loads(out)["connection"]["address"] == "study"
    assert sum(map(bool, shown)) == 1 and "folder: lab" in shown[-1]
    manifest = folder / "extension.yaml"
    manifest.write_text(manifest.read_text().replace("version: 1.0.0", "version: 1.1.0"))
    args = ["upgrade", "minimal", "--to", "1.1.0", "--source", str(folder), "--json"]
    code, out, _ = run(*args, "--check")
    assert code == 0 and json.loads(out)["status"] == "planned" and sum(map(bool, shown)) == 1
    code, out, _ = run(*args)
    assert code == 0 and json.loads(out)["status"] == "upgraded" and sum(map(bool, shown)) == 2
