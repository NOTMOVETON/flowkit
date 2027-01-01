"""The MCP server, driven over pipes as a host does it."""

import io
import json
import os
import queue
import subprocess
import sys
import time
from threading import Event, Thread

import pytest

from adapter_support import REPOSITORY, hook
from flowkit.adapters.common.agent import Services
from flowkit.adapters.common.host import Host
from flowkit.adapters.hosts import HOSTS
from flowkit.adapters.mcp import serve
from flowkit.adapters.mcp.calls import Caller
from flowkit.adapters.mcp.server import _Connection
from flowkit.adapters.mcp.tools import ADDITIVE, READ_ONLY, describe_tools
from flowkit.kernel import api


class Client:
    """A server process and one conversation with it."""

    def __init__(self, *host, cwd, **environ):
        self.process = subprocess.Popen(
            [sys.executable, "-m", "flowkit.adapters.cli", "mcp", *host], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            text=True, cwd=cwd, env={**os.environ, "PYTHONPATH": str(REPOSITORY), **environ})
        self.count = 0

    def request(self, method, **params):
        self.count += 1
        self.send({"jsonrpc": "2.0", "id": self.count, "method": method, "params": params})
        reply = json.loads(self.process.stdout.readline())
        assert reply["id"] == self.count
        return reply

    def send(self, message):
        self.process.stdin.write((message if isinstance(message, str) else json.dumps(message)) + "\n")
        self.process.stdin.flush()

    def call(self, name, meta=None, **arguments):
        extra = {"_meta": meta} if meta else {}
        result = self.request("tools/call", name=name, arguments=arguments, **extra)["result"]
        text, = result["content"]
        return text["text"], result["isError"]


@pytest.fixture
def client():
    started = []

    def start(*host, **options):
        started.append(Client(*host, **options))
        return started[-1]
    yield start
    for item in started:
        item.process.stdin.close()
        assert item.process.wait(timeout=20) == 0
        item.process.stdout.close()


def test_handshake_and_tools(client, tmp_path):
    server = client("claude", cwd=tmp_path)
    hello = server.request("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={})["result"]
    assert hello["protocolVersion"] == "2025-06-18" and hello["capabilities"] == {"tools": {"listChanged": False}}
    assert hello["serverInfo"]["name"] == "flowkit" and "flowkit_open" in hello["instructions"]
    server.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    tools = {tool["name"]: tool for tool in server.request("tools/list")["result"]["tools"]}
    assert set(tools) == {"flowkit_" + command.name.replace(".", "_").replace("-", "_") for command in api.COMMANDS
                          if command.audience == "agent"}
    assert not {"flowkit_allow", "flowkit_approve", "flowkit_install", "flowkit_config"} & set(tools)
    assert server.request("ping")["result"] == {}
    assert server.request("server/discover")["error"]["code"] == -32601


def test_schemas_come_from_the_table():
    table = {command.name: command for command in api.COMMANDS}
    tools = {tool["name"]: tool for tool in describe_tools(HOSTS["claude"])}
    schema = tools["flowkit_register"]["inputSchema"]
    assert set(schema["properties"]) == {*table["register"].arguments["properties"], "project_root", "_session"}
    assert schema["required"] == ["instance", "paths"] and "_session" not in table["register"].arguments["properties"]
    about = schema["properties"]["_session"]["description"]
    assert about.startswith("Filled in by the FlowKit plugin.") and "never make one up" in about
    assert tools["flowkit_open"]["_meta"]["anthropic/alwaysLoad"] is True
    assert not any("_meta" in tool for tool in describe_tools(HOSTS["codex"]))
    json.dumps(list(tools.values()))


def test_the_added_arguments_hide_nothing():
    for command in api.COMMANDS:
        assert not {"project_root", "_session"} & set(command.arguments["properties"]), command.name


def test_hints_name_real_agent_commands():
    known = {command.name for command in api.COMMANDS if command.audience == "agent"}
    assert known >= READ_ONLY | ADDITIVE and not READ_ONLY & ADDITIVE


def test_authoring_tools_distinguish_new_files_from_a_manifest_edit():
    tools = {tool["name"]: tool for tool in describe_tools(Host())}
    new = tools["flowkit_new_extension"]
    assert set(new["inputSchema"]["required"]) == {"id", "description"}
    assert new["annotations"]["destructiveHint"] is False
    version = tools["flowkit_extension_version"]
    assert set(version["inputSchema"]["properties"]["bump"]["enum"]) == {"major", "minor", "patch"}
    assert "annotations" not in version


def test_feedback_tool_names_schema_and_hints():
    tools = {tool["name"]: tool for tool in describe_tools(Host())}
    assert {"flowkit_extension_rules", "flowkit_copy_extension"} <= set(tools)
    add = tools["flowkit_feedback_add"]
    assert set(add["inputSchema"]["required"]) == {"words", "expected", "actual"}
    assert "session_info" not in add["inputSchema"]["properties"]
    assert add["annotations"] == {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}
    for action in ("list", "show", "report"):
        assert tools[f"flowkit_feedback_{action}"]["annotations"]["readOnlyHint"] is True
    assert "annotations" not in tools["flowkit_feedback_close"]


def test_a_call_and_its_errors(client, space):
    server = client(cwd=space.root / "notes")
    assert server.call("flowkit_status")[0].startswith(f"root: {space.root}\napproved: true")
    text, failed = server.call("flowkit_map", instance="none")
    assert failed and text.startswith("unknown_instance: ")
    text, failed = server.call("flowkit_map")
    assert failed and text.startswith("schema_validation: ")
    assert server.request("tools/call", name="flowkit_allow", arguments={})["error"]["code"] == -32602
    assert server.request("tools/call", name="flowkit_map", arguments=[1])["error"]["code"] == -32602


def test_open_is_acknowledged_after_the_answer(client, space):
    server = client(cwd=space.root)
    first, failed = server.call("flowkit_open", address="notes")
    assert not failed and "# Working with FlowKit" in first and "token" not in first
    second, _ = server.call("flowkit_open", address="notes")
    assert "# Working with FlowKit" not in second and "# notes" in second
    assert "# Working with FlowKit" in server.call("flowkit_open", address="notes", full=True)[0]


def test_a_search_needs_no_instance(client, space):
    space.write("notes/n.md", "motor")
    space.ok("register", instance="notes", paths=["n.md"])
    text, failed = client(cwd=space.root).call("flowkit_search", query="motor")
    assert not failed and "ref: notes:n" in text


def test_a_subagent_gets_the_entry_text_once(client, space):
    """The parent delegates without a key of the subagent, whose two calls are those of the first live run."""
    server = client("claude", cwd=space.root, CLAUDE_CODE_SESSION_ID="s1", CLAUDE_PROJECT_DIR=str(space.root))
    text, failed = server.call("flowkit_assignments_create", address="notes.initialize", inputs={}, delegate=True,
                               request_id="r")
    assert not failed, text
    record = api.load_value(text)
    assert record["session"] is None and record["owner_session"] == "claude:s1"
    worker = {"_session": "claude:s1:worker"}
    first, failed = server.call("flowkit_open", assignment=record["id"], **worker)
    assert not failed and first.count("# Working with FlowKit") == 1 and "## What you decide" in first
    second, failed = server.call("flowkit_open", address="notes", **worker)
    assert not failed and "# notes" in second
    assert "# Working with FlowKit" not in second and "## What you decide" not in second
    assert "# Working with FlowKit" in server.call("flowkit_open", address="notes", full=True, **worker)[0]
    text, failed = server.call("flowkit_open", assignment=record["id"], _session="claude:s1:other")
    assert failed and text.startswith("assignment_claimed: ")


def test_agents_are_told_apart_by_the_hidden_argument(client, space):
    server = client("claude", cwd=space.root, CLAUDE_CODE_SESSION_ID="s1", CLAUDE_PROJECT_DIR=str(space.root))
    assert "# Working" in server.call("flowkit_open", address="notes")[0]
    # The server falls back to the session that started it.
    assert "# Working" not in server.call("flowkit_open", address="notes", _session="claude:s1")[0]
    assert "# Working" in server.call("flowkit_open", address="notes", _session="claude:s1:worker")[0]
    text, failed = server.call("flowkit_open", _session="a b")
    assert failed and text.startswith("invalid_session: ")


def test_codex_calls_are_told_apart_by_their_thread(client, space, tmp_path):
    server = client("codex", cwd=space.root)
    main, worker = {"threadId": "main", "sessionId": "main"}, {"threadId": "worker", "sessionId": "main"}
    text, failed = server.call("flowkit_map", main, instance="notes")
    assert failed and text.startswith("project_required: ")  # The folder of the server says nothing in Codex.
    assert "# Working" in server.call("flowkit_open", main, address="notes", project_root=str(space.root / "notes"))[0]
    assert "# Working" not in server.call("flowkit_open", main, address="notes", _session="codex:worker")[0]
    assert "# Working" in server.call("flowkit_open", worker, address="notes", project_root=str(space.root))[0]


def test_a_hook_and_later_calls_share_the_session(client, space, services):
    for host, meta, session in (("claude", None, "claude:x"), ("codex", {"threadId": "x"}, None)):
        payload = {"session_id": "x", "cwd": str(space.root), "hook_event_name": "SessionStart", "source": "startup"}
        assert hook(host, services, payload)[2] == 0
        server = client(host, cwd="/")
        text, failed = server.call("flowkit_open", meta, address="notes", **({"_session": session} if session else {}))
        assert not failed and "# Working" not in text and "# notes" in text


def test_a_session_stays_in_its_project(client, space, tmp_path):
    other = tmp_path / "other"
    api.dispatch("init", {}, human=True, root=other)
    server = client(cwd=space.root)
    assert not server.call("flowkit_status")[1]
    text, failed = server.call("flowkit_status", project_root=str(other))
    assert failed and text.startswith("project_mismatch: ")
    assert not server.call("flowkit_status", project_root=str(other), _session="another")[1]
    assert server.call("flowkit_status", project_root="other")[0].startswith("invalid_path: ")
    assert server.call("flowkit_status", project_root="/")[0].startswith("project_not_found: ")


def test_an_unapproved_project_is_neither_shown_nor_bound(client, space, services):
    api.dispatch("revoke", {}, human=True, root=space.root)
    server = client(cwd=space.root)
    text, failed = server.call("flowkit_open", _session="k")
    assert failed and text.startswith("project_not_approved: ")
    assert services.bindings.find("k") is None


def _exchange(host, services, *messages, environ=None):
    stdout = io.StringIO()
    lines = [item if isinstance(item, str) else json.dumps(item) for item in messages]
    assert serve(host, services, environ or {}, io.StringIO("\n".join([*lines, ""])), stdout) == 0
    return [json.loads(line) for line in stdout.getvalue().splitlines()]


def _call(request, name, meta=None, **arguments):
    return {"jsonrpc": "2.0", "id": request, "method": "tools/call",
            "params": {"name": name, "arguments": arguments, **({"_meta": meta} if meta else {})}}


@pytest.mark.parametrize("host", ["claude", "codex"])
@pytest.mark.parametrize("mcp_version", [None, "12.3.5"])
def test_feedback_calls_send_each_agents_own_session_details(host, mcp_version, space, services, monkeypatch, tmp_path):
    transcript = str(tmp_path / "parent.jsonl")
    worker_transcript = str(tmp_path / "worker.jsonl") if host == "codex" else transcript
    hook_version = "12.3.4"
    common = {"session_id": "parent", "cwd": str(space.root)}
    with monkeypatch.context() as startup:
        startup.setenv("FLOWKIT_PLUGIN_VERSION", hook_version)
        assert hook(host, services, {**common, "source": "startup", "transcript_path": transcript},
                    "SessionStart")[2] == 0
        assert hook(host, services, {**common, "agent_id": "worker", "transcript_path": worker_transcript},
                    "SubagentStart")[2] == 0

    def record(number, identifier, claude_key):
        meta = {"threadId": identifier} if host == "codex" else None
        key = {"_session": f"claude:{claude_key}"} if host == "claude" else {}
        return _call(number, "flowkit_feedback_add", meta, target="flowkit", words="Exact words",
                     expected="First", actual="Second", **key)

    environ = {"FLOWKIT_PLUGIN_VERSION": mcp_version} if mcp_version else {}
    replies = _exchange(HOSTS[host], services, record(1, "parent", "parent"), record(2, "worker", "parent:worker"),
                        environ=environ)
    assert len(replies) == 2 and all(not reply["result"]["isError"] for reply in replies)
    asked = {}
    for reply in replies:
        text = reply["result"]["content"][0]["text"]
        number, target = text.split(" · ")
        assert target == "flowkit"
        remark = space.ok("feedback.show", id=number.removeprefix("#"))
        asked[reply["id"]] = remark["session"]
        assert (remark["words"], remark["expected"], remark["actual"]) == ("Exact words", "First", "Second")
    worker_key = f"{host}:parent:worker" if host == "claude" else f"{host}:worker"
    version = mcp_version or hook_version
    assert asked == {
        1: {"key": f"{host}:parent", "host": host, "id": "parent", "transcript_path": transcript,
            "plugin_version": version},
        2: {"key": worker_key, "host": host, "id": "worker", "plugin_version": version,
            **({"transcript_path": worker_transcript} if host == "codex" else {})},
    }


def test_malformed_messages(services):
    replies = _exchange(Host(), services, "{", '{"id": 1, "id": 2}', "[]",
                        {"jsonrpc": "2.0", "id": None, "method": "ping"}, {"id": 1, "method": "ping"}, "",
                        {"jsonrpc": "2.0", "id": 4, "method": "ping", "params": []},
                        {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": []}},
                        {"jsonrpc": "2.0", "id": 5, "method": "ping"})
    assert [item.get("error", {}).get("code") for item in replies] == [-32700] * 3 + [-32600] * 2 + [-32602, None]


def test_nothing_is_acknowledged_when_the_client_is_gone(space, fake):
    class Closed(io.StringIO):
        def write(self, text):
            raise BrokenPipeError

    kernel, prepared = fake(status={"approved": True}, open={"text": "entry", "token": "t"}, ack={"acknowledged": True})
    request = json.dumps(_call(1, "flowkit_open", project_root=str(space.root))) + "\n"
    assert serve(Host(), prepared, {}, io.StringIO(request), Closed()) == 0
    assert kernel.named("open") and not kernel.named("ack")
    assert _exchange(Host(), prepared, request)[0]["result"]["content"] == [{"type": "text", "text": "entry"}]
    assert kernel.named("ack") == [{"token": "t"}]


def test_the_folder_of_the_session_goes_with_open(space, fake):
    kernel, prepared = fake(status={"approved": True, "instances": []}, open={"text": "entry"})
    hook("codex", prepared, {"session_id": "x", "cwd": str(space.root / "notes"), "hook_event_name": "SessionStart",
                             "source": "startup"})
    _exchange(HOSTS["codex"], prepared, _call(1, "flowkit_open", {"threadId": "x"}, address="notes"))
    assert kernel.named("open")[-1] == {"address": "notes", "cwd": str(space.root / "notes")}


def test_a_waiting_call_holds_up_nobody(space, fake):
    """One agent waits for a file while another one works; a cancelled call gets no answer."""
    released, answers = Event(), queue.Queue()

    class Output(io.StringIO):
        def write(self, text):
            answers.put(json.loads(text))
            return len(text)

    def search(args):
        assert released.wait(10)
        return {"text": args["query"]}

    _, prepared = fake(status={"approved": True}, search=search)
    reader, writer = os.pipe()
    with os.fdopen(reader) as stdin, os.fdopen(writer, "w") as requests:
        server = Thread(target=serve, args=(Host(), prepared, {}, stdin, Output()))
        server.start()

        def send(message):
            requests.write(json.dumps(message) + "\n")
            requests.flush()
        root = str(space.root)
        send(_call(1, "flowkit_search", project_root=root, instance="notes", query="slow"))
        send(_call(2, "flowkit_search", project_root=root, instance="notes", query="cancelled"))
        send({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 2}})
        send(_call(3, "flowkit_status", project_root=root))
        assert answers.get(timeout=10)["id"] == 3
        released.set()
        assert answers.get(timeout=10)["id"] == 1
        requests.close()
        server.join(10)
    assert not server.is_alive() and answers.empty()


@pytest.mark.parametrize(("host", "given", "sent"), [("codex", {}, 50), ("codex", {"timeout": 20}, 20),
                                                     ("claude", {}, None), ("claude", {"timeout": 3600}, 1790)])
def test_waiting_ends_before_the_host_gives_up(space, fake, host, given, sent):
    kernel, prepared = fake(status={"approved": True}, wait={"text": ""})
    _exchange(HOSTS[host], prepared, _call(1, "flowkit_wait", project_root=str(space.root),
                                             instance="notes", paths=["a.md"], **given))
    assert kernel.named("wait") == [{"instance": "notes", "paths": ["a.md"], **({"timeout": sent} if sent else {})}]


@pytest.mark.parametrize(("host", "given", "sent"), [("codex", {}, 50), ("codex", {"seconds": 20}, 20),
                                                     ("claude", {}, 1790), (None, {}, None)])
def test_indexing_ends_before_the_host_gives_up(space, fake, host, given, sent):
    kernel, prepared = fake(status={"approved": True}, index={"documents": 0})
    _exchange(HOSTS.get(host, Host()), prepared, _call(1, "flowkit_index", project_root=str(space.root),
                                                       action="sync", **given))
    assert kernel.named("index") == [{"action": "sync", **({"seconds": sent} if sent else {})}]


@pytest.mark.parametrize(("host", "longest"), [("codex", 50), ("claude", 1790), (None, None)])
def test_the_description_of_wait_names_the_limit_of_the_host(host, longest):
    tools = {tool["name"]: tool for tool in describe_tools(HOSTS.get(host, Host()))}
    about = tools["flowkit_wait"]["description"]
    assert ("call the tool again" in about) == bool(longest) and (not longest or f"at most {longest} seconds" in about)


def test_other_calls_are_answered_while_one_waits(client, space):
    file = space.write("notes/plan.md", "one\n")
    space.ok("register", instance="notes", paths=["plan.md"])
    server = client(cwd=space.root)
    server.send(_call(100, "flowkit_wait", instance="notes", paths=["plan"], timeout=30, _session="waiting"))
    for _ in range(3):
        text, failed = server.call("flowkit_open", address="notes", _session="working")  # answered first
        assert not failed
    assert "# Working with FlowKit" not in text
    file.write_text("two\n")
    reply = json.loads(server.process.stdout.readline())
    assert reply["id"] == 100 and "+two" in reply["result"]["content"][0]["text"]


def test_a_cancelled_wait_tells_the_edit_to_the_next_one(client, space):
    file = space.write("notes/plan.md", "one\n")
    space.ok("register", instance="notes", paths=["plan.md"])
    space.ok("describe", instance="notes", note="plan", on_change="notify")
    server = client(cwd=space.root)
    server.send(_call(100, "flowkit_wait", instance="notes", paths=["plan"], timeout=30))
    assert server.request("ping")["result"] == {}
    server.send({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 100}})
    # Longer than a poll, so that a call that goes on would notice the edit first.
    time.sleep(1)
    file.write_text("two\n")
    time.sleep(1)
    assert space.notes()["plan.md"]["edition"] == 1
    text, failed = server.call("flowkit_wait", instance="notes", paths=["plan"], timeout=20)
    assert not failed and "+two" in text


@pytest.mark.parametrize(("cancelled", "confirmed"), [(False, [{"token": "t"}]), (True, [])])
def test_an_answer_that_nobody_reads_is_not_confirmed(space, fake, cancelled, confirmed):
    """The call can be cancelled after ``wait`` has looked for that the last time, even while its answer is written."""
    kernel, prepared = fake(status={"approved": True}, wait={"text": "+two", "token": "t"}, ack={})
    written = Event()

    class Output(io.StringIO):
        def flush(self):
            if cancelled:
                connection.receive(json.dumps({"jsonrpc": "2.0", "method": "notifications/cancelled",
                                               "params": {"requestId": 1}}))
            written.set()

    stdout = Output()
    connection = _Connection(stdout, Host(), Caller(Host(), prepared, {}))
    connection.receive(json.dumps(_call(1, "flowkit_wait", project_root=str(space.root), instance="notes",
                                        paths=["a.md"])))
    connection.finish(10)
    assert written.is_set() and '"token"' not in stdout.getvalue() and "+two" in stdout.getvalue()
    assert kernel.named("ack") == confirmed


HUMAN = [command.name for command in api.COMMANDS if command.audience == "human"]


@pytest.mark.parametrize("host", [None, *HOSTS])
def test_human_commands_and_run_are_never_tools(space, services, monkeypatch, host):
    """Neither under any spelling of its name nor when the server happens to run in a terminal."""
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True, raising=False)
    asked = []

    def dispatch(command, args, **options):
        asked.append((command, options))
        return services.dispatch(command, args, **options)
    names = [spelling for name in [*HUMAN, "run"] for spelling in (
        "flowkit_" + name.replace(".", "_").replace("-", "_"), f"flowkit_{name}", name)]
    replies = _exchange(HOSTS.get(host, Host()), Services(dispatch, services.bindings),
                        *(_call(number, name, project_root=str(space.root)) for number, name in enumerate(names)),
                        _call("external", "flowkit_config", key="search.external", value=True,
                              project_root=str(space.root)))
    assert len(replies) == len(names) + 1 and {reply["error"]["code"] for reply in replies} == {-32602}
    assert asked == [] and {"config", "allow", "approve", "install", "allow-path"} <= set(HUMAN)


def test_the_kernel_itself_refuses_agents(space):
    for command in api.COMMANDS:
        if command.audience == "human":
            args = {"key": "search.external", "value": True} if command.name == "config" else {}
            refused = api.dispatch(command.name, args, session="k", root=space.root)
            assert refused["error"]["code"] in ("human_required", "schema_validation"), command.name
    assert api.dispatch("config", {"key": "search.external", "value": True}, session="k", root=space.root)[
        "error"]["code"] == "human_required"


@pytest.mark.parametrize("host", list(HOSTS))
def test_hooks_run_agent_commands_only(space, services, monkeypatch, host):
    """Every event, also one named like a command, with arguments that ask for more."""
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True, raising=False)
    asked = []

    def dispatch(command, args, **options):
        asked.append((command, set(options)))
        return services.dispatch(command, args, **options)
    file = space.write("notes/plan.md", "one\n")
    config = (space.root / "flowkit.yaml").read_bytes()
    prepared = Services(dispatch, services.bindings, pause=lambda seconds: None)
    events = ["SessionStart", "SubagentStart", "PreToolUse", "PostToolUse", "FileChanged", "wake", "Stop", *HUMAN]
    for event in events:
        payload = {"session_id": "s", "agent_id": "w", "cwd": str(space.root), "hook_event_name": event,
                   "source": "startup", "file_path": str(file), "human": True,
                   "tool_name": "apply_patch" if host == "codex" else "mcp__plugin_flowkit_flowkit__flowkit_config",
                   "tool_input": {"file_path": str(file), "key": "search.external", "value": True, "human": True,
                                  "command": "*** Begin Patch\n*** Update File: notes/plan.md\n*** End Patch\n"}}
        assert hook(host, prepared, payload)[2] == 0
        assert hook(host, prepared, payload, event)[2] in (0, 2)
    agent = {command.name for command in api.COMMANDS if command.audience == "agent"}
    assert {"status", "open", "note-status"} <= {name for name, _ in asked} <= agent | {"note-status"}
    assert not any("human" in options for _, options in asked)
    assert (space.root / "flowkit.yaml").read_bytes() == config


def test_waiting_returns_the_edit_of_the_owner(client, space):
    file = space.write("notes/plan.md", "one\n")
    space.ok("register", instance="notes", paths=["plan.md"])
    server = client(cwd=space.root)
    text, failed = server.call("flowkit_wait", instance="notes", paths=["plan"], timeout=0.5)
    assert not failed and "None of these files changed" in text
    file.write_text("two\n")
    text, failed = server.call("flowkit_wait", instance="notes", paths=["plan"], timeout=20)
    assert not failed and "-one" in text and "+two" in text


def test_a_server_keeps_what_its_calls_can_share(monkeypatch):
    """The command line gives one store to all calls of a server, and none to a single command."""
    from flowkit.adapters.cli import main
    used = []

    def dispatch(command, args, *, kept=None, **where):
        used.append(kept)
        return {"ok": True, "searched": []}
    monkeypatch.setattr(api, "dispatch", dispatch)
    calls = [{"jsonrpc": "2.0", "id": number, "method": "tools/call",
              "params": {"name": "flowkit_extensions", "arguments": {}}} for number in (1, 2)]
    monkeypatch.setattr("sys.stdin", io.StringIO("".join(json.dumps(call) + "\n" for call in calls)))
    monkeypatch.setattr("sys.stdout", io.StringIO())
    assert main(["mcp"]) == 0
    assert len(used) >= 2 and isinstance(used[0], api.Kept) and all(item is used[0] for item in used)
