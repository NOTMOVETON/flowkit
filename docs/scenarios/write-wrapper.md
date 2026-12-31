# How do I connect another agent environment?

If the environment can start an MCP server, begin with `flowkit mcp` and the line in `AGENTS.md`; that needs no code. For more, that is an entry at the start, edits registered by themselves and a session key the agent never has to think of, you write one class derived from `Host` and name it in one table. This note does it for an invented environment, Pal, in a clone of FlowKit in `~/flowkit`. In the end a conversation in Pal opens a project, saves a note and calls a tool, all under one key.

## First without code

`flowkit mcp` serves any client that speaks MCP over standard input and output. The agent then has all tools. It passes its own key in `_session` and names the project in `project_root` if the server does not start inside it. In a shell every command works anyway: [How does an agent use FlowKit without a plugin?](work-without-plugin.md)

What is missing then is what only the environment can give: a moment before the first word, a sign that a file was saved, the identity of each agent. Look in its documentation for the answers to five questions, since they are the members of `Host`:

| Question | Member | Default, if there is no answer |
|---|---|---|
| Does it run a program at certain events, and what does it send? | `hook(event, payload, services)` | Every event gets an empty answer |
| Does a tool call carry the id of the conversation? | `call_key(meta)` | No. Then the key comes from `_session` or the process |
| Can a hook change the arguments of a tool call? | `fills_session_key = True`, and `hook` does it | `False`: the entry tells the agent its key |
| Do the variables of a started process name the conversation or the project? | `process_key(environ)`, `process_folder(environ)` | No key; the working folder of the server |
| How long may a call last, and does it read extra data of tools? | `call_seconds`, `tool_meta` | No limit, nothing extra |

`name` is the last member. It stands on the command line and at the beginning of each key.

Pal has two events. `hello` comes when a conversation begins, `saved` after its editor wrote a file. Both send JSON with the number of the conversation and the folder. What Pal should tell the agent is expected as `{"tell": "…"}`. Every tool call carries the number in `_meta.talk`, and Pal waits 60 seconds for an answer.

<!-- setup
shim="$(command -v flowkit)"
repo="$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$shim")"
python="$(sed -n '1s/^#!//p' "$shim")"
mkdir -p ~/flowkit/tests ~/flowkit/docs/reference
cp -r "$repo/flowkit" "$repo/scripts" "$repo/pyproject.toml" ~/flowkit/
cp -r "$repo/tests/kernel" "$repo/tests/adapters" ~/flowkit/tests/
cp -r "$repo/docs/reference/commands" ~/flowkit/docs/reference/
find ~/flowkit -name __pycache__ -prune -exec rm -r {} +
sed -i "3s|'.*'|'$HOME/flowkit'|" "$shim"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$HOME/flowkit' exec '$python' -B \"\$@\""; } > "$(dirname "$shim")/python"
chmod +x "$(dirname "$shim")/python"
mkdir -p ~/trial && cd ~/trial
flowkit init
mkdir -p robotics/claims
printf '# Захват\n\n## Почему проскальзывает\n\nГладкая накладка.\n\n## Что проверить\n\n### Сила\n' > robotics/claims/grip.md
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit register robotics claims/grip.md --about "Why the gripper slips"
cd ~/flowkit
-->
## 1. Write the module

This is `flowkit/adapters/pal/host.py`:

<!-- file: flowkit/adapters/pal/host.py -->
```python
"""Translate between Pal and the shared wrapper code."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from ..common.agent import Services
from ..common.budget import Budget, fit_lines
from ..common.edits import Edit
from ..common.entry import Message, Seat, session_entry
from ..common.host import Host, Reply
from ..common.payload import InvalidPayload, folder_field, text_field
from ..common.registration import register_edits
from ..common.sessions import agent_key

_BUDGET = Budget(8_000)


class PalHost(Host):
    """Pal announces a conversation as ``hello`` and a written file as ``saved``."""

    name = "pal"
    call_seconds = 60

    def hook(self, event: str, payload: Mapping[str, Any], services: Services) -> Reply:
        """Answer an event."""
        handler = {"hello": _hello, "saved": _saved}.get(event)
        return handler(payload, services) if handler else Reply()

    def call_key(self, meta: Mapping[str, Any]) -> str | None:
        """The conversation that made the call."""
        return agent_key(self.name, meta.get("talk"))

    def process_folder(self, environ: Mapping[str, str]) -> Path | None:
        """Nothing: one server works for all conversations."""
        return None


def _key(payload: Mapping[str, Any]) -> str:
    key = agent_key(PalHost.name, payload.get("talk"))
    if key is None:
        raise InvalidPayload("The event names no usable conversation.")
    return key


def _tell(message: Message) -> Reply:
    return Reply({"tell": message.text}, confirm=message.confirm) if message.text else Reply()


def _hello(payload: Mapping[str, Any], services: Services) -> Reply:
    seat = Seat(_key(payload), folder_field(payload, "folder"), f"{PalHost.name}:<number>")
    return _tell(session_entry(services, seat, "startup", _BUDGET))


def _saved(payload: Mapping[str, Any], services: Services) -> Reply:
    folder = folder_field(payload, "folder")
    text = register_edits(services, _key(payload), folder, [Edit(folder / text_field(payload, "file"))])
    return _tell(Message(fit_lines(text, _BUDGET, "The message was cut here.")))
```

Nothing in it opens a project, compares files or writes a sentence about notes. `session_entry` and `register_edits` do this for every environment. The module picks fields out of the payload and puts a text into the form Pal expects.

Two rules matter more than the rest:

- **One agent, one key.** `hook` and `call_key` must build the same key for the same agent, with `agent_key`. If they differ, the tool call does not find the project that the hook remembered, and an agent's own edits look like somebody else's.
- **Confirm after writing.** Pass `message.confirm` on in the `Reply`. The runner calls it when the text has left the process. If you drop it, the agent gets the same entry again and again; if you call it yourself before that, a lost text counts as told.

## 2. Name it in the table

`HOSTS` in `flowkit/adapters/hosts.py` holds one object of each class. The edit adds an import and the object:

<!-- run -->
```sh
echo '"""The wrapper of Pal."""

from .host import PalHost

__all__ = ["PalHost"]' > flowkit/adapters/pal/__init__.py
sed -i 's/^from .common.host import Host$/&\nfrom .pal import PalHost/; s/(ClaudeHost(), CodexHost())/(ClaudeHost(), CodexHost(), PalHost())/' flowkit/adapters/hosts.py
grep Pal flowkit/adapters/hosts.py
```

<!-- output -->
```
from .pal import PalHost
HOSTS: Mapping[str, Host] = MappingProxyType({host.name: host for host in (ClaudeHost(), CodexHost(), PalHost())})
```

`flowkit hook pal <event>` and `flowkit mcp pal` exist from now on. The parser takes the names from the table.

## 3. Play the environment

No environment is needed to try it: a hook is a program that reads JSON. In `~/trial` there is a project with the instance `robotics`. First the conversation number 7 begins:

<!-- run -->
```sh
cd ~/trial
echo "{\"talk\": \"7\", \"folder\": \"$PWD\"}" | flowkit hook pal hello > hello.json
python -c 'import json; print(json.load(open("hello.json"))["tell"])' | tail -4
```

<!-- output -->
```
- `robotics` — core@1.0.0 — Wiki about robots

FlowKit commands are available as tools named `flowkit_<command>`. The FlowKit session key of this agent is `pal:7`; every call takes it as `_session`, the command line as `--session`. Every subagent has its own key, `pal:<number>`; `flowkit_assignments_create` with `delegate` hands it work.
```

Before these lines stands the entry of the project. The last paragraph names the key, because Pal cannot fill it in by itself. For an environment that sends the key with each call the agent may ignore it.

Now Pal's editor saves a new note that mentions the first one:

<!-- run -->
```sh
echo "# Which sensor sees the slip, see [the gripper](grip.md)" > robotics/claims/sensor.md
echo "{\"talk\": \"7\", \"folder\": \"$PWD\", \"file\": \"robotics/claims/sensor.md\"}" | flowkit hook pal saved
```

<!-- output -->
```
{"tell": "FlowKit registered the edit in `robotics`. The kernel reports:\n- `sensor` (claims/sensor.md, edition 1)\n  - the text links to `grip` (line 1) without a relation in the map; `link` adds one"}
```

And the agent calls a tool. The server is started in another folder on purpose:

<!-- run -->
```sh
cd /
echo '{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "flowkit_check", "arguments": {}, "_meta": {"talk": "7"}}}' |
  flowkit mcp pal | python -c 'import json, sys; print(json.load(sys.stdin)["result"]["content"][0]["text"])'
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 2
```

**You are done when** this works: the server found the project although nobody named it. It knows it by the key `pal:7`, for which the hook `hello` has left a note in the data folder of the user. And both notes are `unchanged`, so the hook has registered the saved one.

## 4. Make the plugin

The rest is not Python. Put into `plugins/pal/` what Pal reads: its manifest, the list of its events with the command to run, the MCP server, and the start script, which you can take from `plugins/claude/scripts/launch.sh` as it is. Copy the skill `skills/flowkit/SKILL.md` too if Pal has something of this kind. Set the time limits of the hooks with care: registering an edit may run an operation of a change rule, so the plugins that exist allow 330 s after an edit and 10 to 30 s for the other events.

Add tests in `tests/adapters`. `tests/adapters/fake_host.py` and `test_adapter_new_host.py` show a small one; `test_adapter_claude.py` shows how to check a wrapper against messages copied from the documentation of the environment. Say in the documents what was tried in the real program and what was only tested against its description.

## When something is wrong with an event

Pal sends a number instead of a text in `folder`, or the project map is damaged. What happens then does not depend on your module:

<!-- run: fails -->
```sh
cd ~/trial
echo '{"talk": "7", "folder": 12}' | flowkit hook pal hello
```

<!-- output -->
```
flowkit hook: The event has no folder.
```

The runner reports the failure on its error output and ends with 1. No text reached the agent, nothing was confirmed, and the session goes on without an entry; the agent can call `flowkit_open` itself. An exception in a handler never blocks the environment, so do not catch errors in your module to keep it alive. Raise `InvalidPayload` when the message is not what the documentation promises.

An error of a command is something else. If `register` is refused, `register_edits` returns the reason as a text for the agent, and the hook ends normally.

## Other events you may have

| Event of the environment | Function in `adapters/common/` |
|---|---|
| A subagent starts | `worker_entry` in `entry.py`. Give the subagent a key of its own: `agent_key(name, talk, worker)` |
| A file is about to be edited, and the edit can be stopped | `warn_before_edits` in `registration.py`. An empty text means: let it through |
| A watched file changed | `watch_paths` and `news_after` in `watching.py`. Return the text as `Reply(wake=…, confirm=…, finish=…)` |
| The history was shortened or cleared, or an old conversation is resumed | `session_entry` with the source `compact`, `clear` or `resume`: it forgets what was told and gives the entry anew |

If the environment has no way to wake an idle agent, leave it out. The agent then uses `wait`, and `call_seconds` makes sure that a call ends 10 seconds before the environment gives up.

A line that you would have to write for the next environment too belongs into `adapters/common`. A line that an agent in a bare shell needs belongs into the kernel: [What does a wrapper do, and what does the kernel not leave to it?](../architecture/wrappers.md) What each environment gives an agent today is listed in [What works by itself in Claude Code, in Codex and in a shell?](../contracts/environments.md)
