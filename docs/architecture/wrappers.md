# What does a wrapper do, and what does the kernel not leave to it?

A wrapper translates between one agent environment and the kernel. It finds out which agent is speaking and in which project, turns events and tool calls into commands, and brings the texts of the kernel to the model in the form and size the environment accepts. It decides nothing about notes, works, permissions or instructions. A person's approval, the check of a path and the way code is run stay in the kernel, so a mistake in a wrapper can lose a message but cannot open a door.

A wrapper has two halves. The plugin in `plugins/<environment>/` is a set of files that the environment reads: a manifest, a list of hooks, the entry of the MCP server, a start script and one skill. The code in `flowkit/adapters/` does the work. Both halves meet in the start script, which runs the program `flowkit` with the words `hook claude` or `mcp claude`.

## The parts of a plugin

| Part | Claude Code, `plugins/claude/` | Codex, `plugins/codex/` |
|---|---|---|
| Manifest | `.claude-plugin/plugin.json` | `plugin.json` |
| MCP server | `.mcp.json` starts `launch.sh mcp claude` | `mcp.json` starts `launch.sh mcp codex` |
| Hooks | `hooks/hooks.json` | `hooks/hooks.json` |
| Start script | `scripts/launch.sh` | `scripts/launch.sh` |
| Skill for a person who names FlowKit | `skills/flowkit/SKILL.md` | the same text |

The start script takes the program from the variable `FLOWKIT_BIN` or, without it, `flowkit` from `PATH`. If there is none, it prints how to install it and ends with 1. The plugin does not contain FlowKit itself, so a plugin and a program of different versions can meet; the program decides what happens.

The skill says how to find the right instance and names the tools. It holds no method: methods are extensions, and they read the same in every environment.

## Which events a wrapper hears

| Event | What the wrapper does | Commands it runs |
|---|---|---|
| A session starts, resumes, or its history was cleared or compacted | Finds the project, remembers it for this session, gives the project entry | `status`, `reset` when history was lost, `open`, `ack`; in Claude Code also `watchlist` |
| A subagent starts | Remembers the project of the parent for it, says in a few lines how to use FlowKit | `status` |
| A FlowKit tool is about to run (Claude Code) | Puts the key of the calling agent into the arguments | none |
| A file is about to be edited | Stops the edit once if somebody else changed the note since its registration | `note-status` with `before_edit` |
| A file was edited | Registers it if it is a note, passes on what the kernel reports | `note-status`, `register` |
| A watched file changed (Claude Code) | Renews the list of watched files; wakes the idle agent when there is news for it | `watchlist`, `changed`, `ack` |
| A tool is called | Finds session and project, runs the command | the one that was called |

Codex offers no event for a changed file. There an agent that wants to hear of changes calls `wait`. What was seen in a live session and what is only tested against documented messages is told in [What works by itself in Claude Code, in Codex and in a shell?](../contracts/environments.md)

Which paths of notes count, what is said about them and when an agent is told of a change belong to other notes: [registration](../contracts/registration.md), [events](events.md) and [what an agent sees when a session starts](../contracts/entries.md).

## One edit, from the event to the answer

The program that a hook starts can be started by hand, since it only reads JSON from its input and writes JSON to its output. The project here has the instance `robotics`, and the session `s-1` has just written a file with its editing tool.

<!-- setup
flowkit init
mkdir -p robotics && flowkit connect core robotics --name robotics --description "Wiki about robots"
mkdir -p robotics/claims && echo "# Датчик" > robotics/claims/sensor.md
flowkit register robotics claims/sensor.md --about "Which sensor sees the slip"
-->
<!-- run -->
```sh
echo "# The gripper slips, see [the sensor](sensor.md)" > robotics/claims/grip.md
cat > edited.json <<END
{"hook_event_name": "PostToolUse", "session_id": "s-1", "cwd": "$PWD", "tool_name": "Write",
 "tool_input": {"file_path": "$PWD/robotics/claims/grip.md"}}
END
flowkit hook claude < edited.json
```

<!-- output -->
```
{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "FlowKit registered the edit in `robotics`. The kernel reports:\n- `grip` (claims/grip.md, edition 1)\n  - the text links to `sensor` (line 1) without a relation in the map; `link` adds one"}}
```

1. `run_hook` in `adapters/common/host.py` reads the payload strictly: one JSON object, no repeated keys. It takes the event from `hook_event_name` and gives both to `ClaudeHost.hook`.
2. `adapters/claude/host.py` picks out what only Claude Code writes this way: the session, the subagent if there is one, the folder and the edited file.
3. `register_edits` in `adapters/common/registration.py` continues for all environments. It finds the project of the session and skips files outside it.
4. `note-status` answers whether the file could be a note. A file in a folder without notes is left alone, so an edit of source code leaves no trace.
5. `register` runs with the key `claude:s-1`. The kernel does the same as for a call from a shell.
6. The wrapper keeps what deserves attention, here a link in the text that the map does not have, and cuts it to the size that Claude Code passes on. If the kernel has nothing to report, the output is empty and the agent sees nothing.

Now somebody else changes the note, and the same session is about to edit it again:

<!-- run -->
```sh
echo "The owner adds a line." >> robotics/claims/grip.md
sed 's/PostToolUse/PreToolUse/' edited.json > before.json
flowkit hook claude < before.json
echo "--- the same edit again"
flowkit hook claude < before.json
```

<!-- output -->
```
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "claims/grip.md in `robotics` was changed since it was registered, and not by you.\n\n    --- registered/claims/grip.md\n    +++ current/claims/grip.md\n    @@ -1 +1,2 @@\n     # The gripper slips, see [the sensor](sensor.md)\n    +The owner adds a line.\n\nShow the owner the difference and ask: `accept robotics grip` keeps the text as it is now, `revert robotics grip` restores the registered text and drops every edit since, or leave it unregistered. If you made the change yourself, for example with a shell command, accept it.\n\nFlowKit stopped this edit once so that you can ask first. Repeat it when the owner has decided; until then it will not be registered."}}
--- the same edit again
```

The first try is refused with the reason, the second goes through without a word. The wrapper only carries the refusal. Whether the edit is somebody else's and whether this session was already told is known to the kernel.

## What `note-status` tells a hook

Both hooks around an edit ask the same command, `note-status <path>`. It has the audience `tool`: a wrapper may call it, and agents are not told about it. Its fields are described in [How does FlowKit notice a changed file, and whose edit is it?](../contracts/change-detection.md) The hooks use them like this.

**After an edit** the hook calls it plainly. It registers the file if `candidate` is true, or if a patch has moved a registered note to this place. In the second case it asks for the old path too and passes `moved_from`. The command changes nothing here.

**Before an edit** the hook adds `before_edit`. The question is then: what is in the file already, before this agent has touched it? If the text differs from the registered one, somebody else has changed it, since this agent registers its own edits. The kernel marks the note as changed from outside for this session and answers with the field `outside`, which has the difference and the choices of the owner in words. The hook stops the edit only if `outside.first` is true, that is when this session hears of the note for the first time since its text was last registered. This is why the second try above went through. A further change by the owner to the same unregistered text does not stop it again. A note with a change rule is never marked and never stopped, because the owner is expected to write into such a file.

The mark is what later makes `register` refuse with `changed_outside`. It works in the hook after the edit as well, so a repeated edit reaches the file and not the map until the owner has decided. What `register` refuses, and in which order, is in [What does registering a note do, and what does it refuse?](../contracts/registration.md)

## Who the agent is

The kernel knows a session only by a text, its [session key](../contracts/session-keys.md). Making the key is the most important duty of a wrapper, because everything that is told once, everything that counts as somebody else's edit and every assignment hangs on it. A key begins with the name of the environment and has an id that the environment gives out: `claude:<session>` for the main agent, `claude:<session>:<agent>` for its subagent, `codex:<thread>`.

The two environments bring the key into a tool call in different ways. Claude Code lets a hook change the arguments of a tool, so the wrapper writes the argument `_session` itself, and its agents never see a key. It never permits the tool by doing so; the question to the person stays as it is. Codex sends the id of the thread with each call, and the MCP server reads it there. If neither is present, the server takes the key the agent passed in `_session`, and after that the key of the process that started it.

A hook and the MCP server are separate processes that share nothing. They have to agree on the project of a session too. The hook writes one small file per session into the data folder of the user, `sessions/<hash>.json`, with the project and the starting folder; the server reads it. The first project wins. An agent that changes into another repository keeps getting the texts of the first one, and a call that names another project is refused with `project_mismatch`. A file that nobody renewed for 30 days is removed. A person's approval is not in this file: the project is only written there after the kernel says that it was approved.

## Text that has to arrive

Environments shorten long texts, each in its own way. The wrapper knows [the limit](../contracts/environments.md) and asks the kernel for an answer that fits, instead of cutting one: the project entry is built by `open` with a budget, so whole sections are left out and named. Reports of hooks are lists of lines; the wrapper cuts them at a line and says so. Environments also give up on a call that lasts too long, so `wait` and `index` get [a time limit](../contracts/mcp-server.md) below that of the environment and answer before it.

`open`, `wait` and `changed` answer with a delivery token. The wrapper removes it from the text, writes the answer and then calls `ack`. Until then the kernel counts nothing as told: [How does FlowKit avoid telling a session the same twice?](../contracts/delivery.md)

## What the kernel does not leave to a wrapper

- **Who is a person.** A command for people needs `human=True`. A wrapper may give it only for somebody at an interactive terminal, so only the command line ever does. An agent that asks for `install` through a tool finds no such tool, and through a shell it gets `human_required` with the line for the person.
- **What a person approved.** A project gives no text to an agent before `flowkit allow`, and no code of an extension runs before its approval. The commands check this themselves. The wrapper asks `status` only to say something helpful instead of an error.
- **Where a path leads.** The kernel follows links first and checks the real place then. A wrapper passes on what it was given.
- **How code runs.** An operation gets a process of its own with nothing from the environment of the agent: [How does an operation run without holding up the project?](operation-run.md)
- **What instructions say.** Texts for agents are in extensions. A wrapper adds only how the tools are called here and which key to use.
- **What is remembered.** A wrapper has no state besides the file for the session. Everything else is in the project, so two environments can work in one project at the same time.

There is one thing the kernel cannot check: that a key belongs to the agent that uses it. An agent that passes the key of another one in a shell call acts as that other one. Keys keep honest agents apart; they are not passwords.

## When a part fails

| What fails | What happens |
|---|---|
| The hook ends with an error | It prints one line to its error output and ends with 1. The edit or the session goes on. The note stays unregistered, and the next `check` or entry shows it as edited |
| The program is missing | The start script says how to install it, for every hook. The tools are absent |
| The answer was built and not written | No `ack`, so the same texts come again with the next answer |
| A kernel command is refused inside a hook | The agent reads the message with its code, for instance that the map cannot be read. The file itself is saved |
| Two watched files change at once | Two processes start and take turns through a lock for the session, so the agent hears the news once |

Without any plugin the kernel is complete. An agent with a shell can run every command an agent may use, but nobody registers its edits, stops it before a foreign change or wakes it: [How does an agent use FlowKit without a plugin?](../scenarios/work-without-plugin.md)

## Where the line runs in a doubtful case

Ask whether an agent in a bare shell needs it too. The difference shown before an edit is useful there as well, so it is part of `check` and `note-status` in the kernel, and the hook only chooses the moment. The rule that a patch of Codex can move a file is a matter of Codex, so it stays in `adapters/`. What two environments share, such as the order of the commands at the start of a session, belongs into `adapters/common/` and not into each of them. Why it is divided this way is in [the decision about thin wrappers](../decisions/thin-wrappers.md); how to write one for another environment is in [How do I connect another agent environment?](../scenarios/write-wrapper.md)
