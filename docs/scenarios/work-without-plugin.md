# How does an agent use FlowKit without a plugin?

Put one line into `AGENTS.md` of the project that tells the agent to begin with `flowkit open`, and have each agent pass a `--session` key of its own. Every command an agent may run exists on the command line, so a shell is enough. An environment that speaks MCP and has no shell can start `flowkit mcp` and get the same commands as tools.

You are the owner. Your agent environment has no FlowKit plugin. [The program is installed](install-program.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
rm -f AGENTS.md
printf '# Правила\n\nОтвечай по-русски.\n' > AGENTS.md
-->

## Tell the agent where to begin

The line is this:

```
This project is managed with FlowKit: begin a session with `flowkit open` and work by what it prints. `flowkit help` lists the commands.
```

`flowkit init --agents-file` adds it to `AGENTS.md`, and also to a `CLAUDE.md` that exists and does not include `AGENTS.md`. In a project that exists already, `status` reminds you while neither file names FlowKit, and gives you the line:

<!-- run -->
```sh
cd ~/wiki
flowkit status
```

<!-- output -->
```
...
agents_hint: 'Neither AGENTS.md nor CLAUDE.md names FlowKit, so agents without its plugin do not find it. Add this line to AGENTS.md: This project is managed with FlowKit: begin a session with `flowkit open` and work by what it prints. `flowkit help` lists the commands.'
...
```

Add it, by hand or through your agent:

<!-- run -->
```sh
printf '\nThis project is managed with FlowKit: begin a session with `flowkit open` and work by what it prints. `flowkit help` lists the commands.\n' >> AGENTS.md
flowkit status | grep -c agents_hint || true
```

<!-- output -->
```
0
```

The hint is gone once one of the two files contains the word FlowKit. Without the plugin your approval is still needed: in a project that you have not allowed, `open` answers `project_not_approved`.

## What the agent does

The line leads the agent to the entry of the project, which holds the instructions for everything else. From there it works with shell commands:

<!-- run -->
```sh
flowkit open --session agent-a
printf '# DDS\n\nDDS передаёт сообщения без брокера.\n' > robotics/dds.md
flowkit register robotics dds.md --session agent-a
```

<!-- output -->
```
# Working with FlowKit
...
- `robotics` — core@1.0.0 — Робототехника
instance: robotics
notes:
- status: new
  path: dds.md
  id: dds
  type: note
  edition: 1
```

Two things that a plugin does by itself are now the agent's own duty: it registers what it edits, and it asks to hear of changes with `flowkit wait`, because nothing wakes it. [What each environment does for an agent](../contracts/environments.md) lists the differences.

The goal is reached when a new session of your agent, asked about the project, runs `flowkit open` without being told and names its instances.

## A key for each agent

FlowKit remembers what each session has received and seen. It does not repeat project texts that a session already has, and it refuses to overwrite a field that the session has not seen. A session is told apart by its key, so agents that work at the same time must not share one:

<!-- run -->
```sh
flowkit open robotics --session agent-a | grep '^# '
echo ---
flowkit open robotics --session agent-b | grep '^# '
```

<!-- output -->
```
# robotics
---
# Working with FlowKit
# Project
# robotics
```

`agent-a` opened the project before, so in front of the instance it is not told the same again; `agent-b` is new and gets everything. What a session asks for by its address it gets every time. After the agent lost earlier messages, `flowkit reset --session <key>` or `--full` gives the texts again: [what is left out](../contracts/delivery.md). Pass the key with `--session` in every call, or set `FLOWKIT_SESSION` in the environment of that agent. Without either, FlowKit derives a key from what runs the command; when it can only use one that all your processes share, `open` says so on standard error and names `--session`: [how the key is found](../contracts/session-keys.md).

## Through MCP

`flowkit mcp` is a server on standard input and output. Configure your environment to start this command as a stdio MCP server, in the folder of the project. Its tools are the agent commands, named `flowkit_<command>`, with dots and dashes written as `_`; the commands that only you can run are not among them.

You can see it answer by sending the messages by hand:

<!-- run -->
```sh
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"flowkit_status","arguments":{}}}' | flowkit mcp \
  | python3 -c 'import json, sys; print(json.loads(sys.stdin.read())["result"]["content"][0]["text"])'
```

<!-- output -->
```
root: /home/you/wiki
approved: true
description: Личная вики
core: core@1.0.0
instances:
- address: robotics
  path: robotics
  extension: core@1.0.0
  description: Робототехника
...
```

A server started outside the project cannot find it: a tool then answers `project_required`, and the agent passes the absolute path in `project_root`. Once a session has worked in a project it stays there, and another `project_root` is refused with `project_mismatch`. [The MCP server](../contracts/mcp-server.md) has the details.
