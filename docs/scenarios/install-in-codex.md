# How do I connect FlowKit to Codex?

With the program installed, run `codex plugin marketplace add ~/flowkit` and `codex plugin add flowkit-v2@flowkit-local` in your terminal, start Codex again and review the hooks of the plugin with `/hooks`. Codex runs the hooks only after that review. `$flowkit` then shows the instances of your project.

**Not checked in a running session of Codex.** The two commands above were run with codex-cli 0.180.0 and install the plugin. The rest is built and tested against the documented messages of Codex: the steps inside Codex on this page, and what you see there, are what the plugin is made for, not an observation.

You are the owner. [The program is installed](install-program.md) from the checkout `~/flowkit`, and `~/wiki` is [a project of yours](start-project.md) with an instance `robotics`.

## Add the plugin

```sh
codex plugin marketplace add ~/flowkit
codex plugin add flowkit-v2@flowkit-local
```

The first command adds the checkout as a source of plugins under the name `flowkit-local`, the second installs the plugin `flowkit-v2` from it. Take that name: the source also lists a plugin `flowkit`, which does not work with this program. `codex plugin list` then shows `flowkit-v2@flowkit-local` as `installed, enabled`. Codex keeps a copy of the plugin, so a newer checkout reaches it only when you [add it again](upgrade-flowkit.md). Without a checkout the install script prints the same commands with the address `https://github.com/NOTMOVETON/flowkit.git`; that way has not been confirmed in Codex.

The plugin brings hooks, the MCP server `flowkit` and one skill, and each starts the installed `flowkit`, or the program named in `FLOWKIT_BIN`.

## Review the hooks

Start Codex again in the folder of the project and run `/hooks`. Look at the hooks of the plugin and accept them. Without this step there is no entry at the start of a session and no registration of edits, even though the tools may be there. An update of the plugin that changes a hook asks for the review again.

## Check the result

It works when:

- a new session in the folder of the project knows its instances without having run a command;
- `$flowkit` makes the agent open the project and list them; `$flowkit robotics` opens one instance, and an address of a skill opens that skill;
- an edit that the agent makes with `apply_patch` to a note is registered by itself.

## What a new session is given

The hook of the plugin passes the message of Codex to `flowkit hook codex`. You can run it by hand to see the text, which also shows that the program side works:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
-->

<!-- run -->
```sh
cd ~/wiki
echo '{"hook_event_name": "SessionStart", "session_id": "trial", "source": "startup", "cwd": "'$PWD'"}' \
  | flowkit hook codex \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["hookSpecificOutput"]["additionalContext"])'
```

<!-- output -->
```
# Working with FlowKit
...
## Instances

- `robotics` — core@1.0.0 — Робототехника

FlowKit commands are available as tools named `flowkit_<command>`. The FlowKit session key of this agent is `codex:trial`; every call takes it as `_session`, the command line as `--session`. Every subagent has its own key, `codex:<agent id>`; `flowkit_assignments_create` with `delegate` hands it work.
```

The key in the last lines is how FlowKit tells one agent from another here: the agent passes it with every call. Without it, texts that one agent received could be left out for another.

## When there is no sign of FlowKit

| What you see | Cause and remedy |
|---|---|
| tools, and no entry and no automatic registration | the hooks are not accepted; run `/hooks` |
| nothing of FlowKit | the plugin is not installed, or Codex was not started again |
| `The FlowKit program was not found: flowkit.` | the program is not on the `PATH` of Codex; [install it](install-program.md) or set `FLOWKIT_BIN` |
| the agent is told that the folder has not been approved | run [`flowkit allow`](open-project-elsewhere.md) in it yourself and start a new session |

Codex differs from Claude Code in what the plugin can do: an idle agent is not woken, one call of `wait` is short, and only edits made with `apply_patch` are seen. The whole comparison: [environments](../contracts/environments.md). To update or remove the plugin: [upgrading](upgrade-flowkit.md), [removing](remove-flowkit.md).
