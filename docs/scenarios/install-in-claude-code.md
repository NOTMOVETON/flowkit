# How do I connect FlowKit to Claude Code?

With the program installed, run `claude plugin marketplace add ~/flowkit` and `claude plugin install flowkit@flowkit` in your terminal, then start a new session in the folder of a project that you approved. The session starts with the entry of the project, the agent has the commands of FlowKit as tools, and `/flowkit:flowkit` shows the instances.

You are the owner. [The program is installed](install-program.md) from the checkout `~/flowkit`, and `~/wiki` is [a project of yours](start-project.md) with an instance `robotics`.

## Add the plugin

```sh
claude plugin marketplace add ~/flowkit
claude plugin install flowkit@flowkit
```

The first command tells Claude Code that the checkout offers plugins, the second installs the one named `flowkit`. `claude plugin list` then shows `flowkit@flowkit` as enabled. Claude Code goes on reading the plugin from the checkout, so do not delete it. Without a checkout, give the address of the repository to the first command: `claude plugin marketplace add https://github.com/NOTMOVETON/flowkit.git`. This is done once for all your projects.

The plugin is thin: it brings hooks, the MCP server `flowkit` and one skill, and each of them starts the installed program. To use another program than the `flowkit` on `PATH`, set `FLOWKIT_BIN` before you start Claude Code.

## Start a session and check

Start a new session in the folder of the project. A session that was running before the installation does not have the plugin's hooks. You see that it works when:

- the agent knows the instances of the project without having run a command: ask "which instances are there?";
- it has tools of FlowKit, shown with names such as `mcp__plugin_flowkit_flowkit__flowkit_open`;
- `/flowkit:flowkit` makes it open the project and list the instances. `/flowkit:flowkit robotics` opens one instance, and an address of a skill opens that skill.

The two commands, the entry of the session, the tools and the automatic registration of edits were checked in Claude Code 2.1.358.

## What a new session is given

You can see it without Claude Code: the hook of the plugin passes the message of Claude Code to `flowkit hook claude`, which answers with the text for the agent. Here a session is imitated by hand:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir ~/clone && printf 'format: 2\n' > ~/clone/flowkit.yaml
-->

<!-- run -->
```sh
cd ~/wiki
echo '{"hook_event_name": "SessionStart", "session_id": "trial", "source": "startup", "cwd": "'$PWD'"}' \
  | flowkit hook claude \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["hookSpecificOutput"]["additionalContext"])'
```

<!-- output -->
```
# Working with FlowKit
...
## Instances

- `robotics` — core@1.0.0 — Робототехника

FlowKit commands are available as tools named `flowkit_<command>`. Use them instead of the command line: they carry the identity of this agent. `flowkit_assignments_create` with `delegate` hands work to a subagent.
```

The lines left out explain to the agent how to work with FlowKit and when to ask you. So you do not have to tell an agent anything about commands: ask for what you want done.

## A project that is not approved

In a clone or a copy that you have not allowed on this machine, the agent gets one sentence and nothing of the project:

<!-- run -->
```sh
cd ~/clone
echo '{"hook_event_name": "SessionStart", "session_id": "trial-2", "source": "startup", "cwd": "'$PWD'"}' | flowkit hook claude
```

<!-- output -->
```
{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "This folder is a FlowKit project that has not been approved on this machine. Ask the person to review it and to run `flowkit allow` in /home/you/clone from their own terminal."}}
```

Run `flowkit allow` there yourself and start a new session. The agent cannot do it: [moving a project to another machine](open-project-elsewhere.md).

In a folder that belongs to no project the plugin says nothing at all. Only its tools are there.

## When there is no sign of FlowKit

| What you see | Cause and remedy |
|---|---|
| no entry and no tools | the plugin is not installed, or the session is older than the installation; install it and start a new session |
| `The FlowKit program was not found: flowkit.` | the program is not on the `PATH` of Claude Code; [install it](install-program.md) or set `FLOWKIT_BIN` |
| tools, and no entry | the folder is not inside a project; `flowkit status` there answers `project_not_found` |
| a tool answers `project_required` | the session does not start inside the project; give the agent the path of the project |

What the plugin does during a session, such as registering edits and waking a waiting agent, and how Claude Code differs from other environments: [environments](../contracts/environments.md). To update or remove the plugin: [upgrading](upgrade-flowkit.md), [removing](remove-flowkit.md).
