"""A new agent environment is one module and one entry in the table of hosts."""

from __future__ import annotations

import io
import json
import sys
from types import MappingProxyType

import pytest

from adapter_support import context
from fake_host import PalHost
from flowkit.adapters import hosts
from flowkit.adapters.cli.main import main


@pytest.fixture
def run(monkeypatch, capsys):
    """Run the command line with Pal in the table; return the exit code and the lines of the answer."""
    monkeypatch.setattr(hosts, "HOSTS", MappingProxyType({**hosts.HOSTS, "pal": PalHost()}))

    def run(*arguments, given):
        monkeypatch.setattr(sys, "stdin", io.StringIO("".join(json.dumps(item) + "\n" for item in given)))
        code = main(arguments)
        return code, [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    return run


def test_hooks_and_tools_work_for_a_new_host(space, run):
    code, (answer,) = run("hook", "pal", "hello", given=[{"talk": "7", "folder": str(space.root)}])
    assert code == 0 and "- `notes`" in context(answer) and "`pal:7`" in context(answer)
    assert run("hook", "pal", "bye", given=[{"talk": "7"}]) == (0, [])
    # The MCP server finds the project by the key that the hook has bound to it.
    code, (tools, opened) = run("mcp", "pal", given=[
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "flowkit_open", "arguments": {"address": "notes"}, "_meta": {"talk": "7"}}}])
    listed = {tool["name"]: tool for tool in tools["result"]["tools"]}
    assert code == 0 and listed["flowkit_open"]["_meta"]["pal/keep"] is True
    assert not opened["result"]["isError"] and "notes" in opened["result"]["content"][0]["text"]
