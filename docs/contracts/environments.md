# What works by itself in Claude Code, in Codex and in a shell?

With the plugin of Claude Code a session gets the entry of the project, has the commands as tools, gets its edits registered and is woken by news. With the plugin of Codex the same holds, except that nothing watches files and nobody wakes an idle agent. In a shell without a plugin nothing happens by itself: every step is a command. What the commands do and answer is the same everywhere, because all of them call the same kernel.

This note keeps three things apart: what the plugins are built and tested for, what was observed in the running program, and what nobody has checked. The plugins are tested in `tests/adapters` against the messages that the documentation of both environments describes. That alone does not show that a running program sends them so.

## What the plugins are built for

| | Claude Code | Codex | Shell without a plugin |
|---|---|---|---|
| The entry of the project arrives when a session starts | yes | yes | no; the agent runs `flowkit open` |
| Commands are tools | yes | yes | no; the agent runs `flowkit <command>` |
| A person calls FlowKit by name | `/flowkit:flowkit [<address>]` | `$flowkit [<address>]` | `flowkit open [<address>]` |
| Edits with the editing tools are registered | yes: `Edit`, `Write`, `NotebookEdit` | yes: `apply_patch` | no; the agent runs `flowkit register` |
| An edit is stopped once if somebody else changed the note before | yes | yes, with `apply_patch` | no; `register` refuses afterwards with `changed_outside` |
| The session key | the plugin fills it in; the agent does not see it | the environment sends it with each tool call; a subagent is told its key at the start | the agent passes `--session <key>` |
| What a session is bound to is watched while it is open | yes | no | no |
| An idle agent is woken by an event | yes | no | no |
| `flowkit wait` returns at the next event | yes | yes, in short calls that the agent repeats | yes |

Three rules hold in all three columns:

- Files that a shell command changes are not registered by themselves, also not if an agent ran it in Claude Code or Codex. Run `register` for them.
- Commands [for a person](human-commands.md) are never tools, and an agent's shell gets `human_required` for them.
- Nobody sends news to a session that is bound to nothing. What binds it is in [When does a session begin and stop hearing of an instance?](bindings.md)

How long one call of `wait` may last as a tool is in [How do the commands behave as MCP tools?](mcp-server.md) The keys are described in [Which key does a session have?](session-keys.md)

## Claude Code

| Event of Claude Code | What the plugin does | Limit |
|---|---|---|
| `SessionStart` | gives the entry of the project and the list of files to watch | 30 s |
| `SubagentStart` | gives a subagent a short entry | 30 s |
| `PreToolUse` for tools of FlowKit | puts the session key into the call | 10 s |
| `PreToolUse` for editing tools | stops the edit once if the note was changed outside | 10 s |
| `PostToolUse` for editing tools | registers the file, and with it runs what its change rule starts | 330 s |
| `FileChanged` | renews the list of watched files; in the background it wakes the agent if there is news for it | 30 s and 330 s |

The plugin permits nothing: whether a tool may run is still decided by the permissions of Claude Code. A stopped edit is no ban. It is needed because both environments pass any other text of a hook on only after the edit. The reason is told once, and the same edit passes when the agent repeats it after the owner has decided. Before and after an edit the plugins ask the kernel with `note-status`, a command that only wrappers use, whether the file is a note at all; other files are left alone.

Claude Code watches files, and for each session only those that tell of something it is bound to. A new file that a program or another session registers wakes the agent too. A file that was only saved into a folder with a change rule wakes it if Claude Code reports changes of folders. Otherwise the file is reported with the next event or `wait`.

## Codex

Codex starts the hooks of a plugin only after the person has allowed them there with `/hooks`. Until then only the tools work.

It has no event for a changed file. An agent that has to hear of changes calls `wait` in a loop or asks with `changed`. Edits arrive as patches; the plugin takes the paths from the patch, renamed files included. The tools take the project folder from the call, because Codex may start the server in the folder of the plugin. The limits in seconds are those of Claude Code: 30 for the start of a session, 10 before an edit, 330 after it.

## A shell or another environment

Without a plugin an agent has to learn of FlowKit from the project. `flowkit init` proposes a line for `AGENTS.md` that tells it to begin with `flowkit open`. An environment that knows MCP but no plugin of FlowKit can start the server with `flowkit mcp`. It then has the tools, but no hooks: nothing arrives at the start, and no edit is registered.

The difference shows in one step. The agent writes a file, and FlowKit does not know it until it is told:

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit connect core robotics >/dev/null
-->
<!-- run -->
```sh
echo "# Привод" > robotics/drive.md
flowkit check robotics
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 0
  new:
  - drive.md
```

<!-- run -->
```sh
flowkit register robotics drive.md
```

<!-- output -->
```
instance: robotics
notes:
- status: new
  path: drive.md
  id: drive
  type: note
  edition: 1
```

A change by somebody else is noticed at the same place, only later than with a plugin: not before the edit, but when the agent registers.

## Sizes

Both environments limit the text that a hook may give to the model. The plugins stay below these limits:

| | Limit of the environment | What the plugin sends at most |
|---|---|---|
| Claude Code, every text of a hook | 10,000 characters; a longer text is replaced by a preview | 9,500 characters, counted as UTF-16 units |
| Codex, entry of the project | 4,000 tokens, raised by the plugin | 15,000 bytes |
| Codex, every other text of a hook | about 2,500 tokens | 9,000 bytes |

Codex estimates four bytes for a token, and a Cyrillic letter takes two bytes in UTF-8. Texts in Russian therefore reach the limit there after about half as many letters.

An entry that is too long is shortened by whole sections, and its last line names those that were left out, so the agent can get them with `flowkit open`. Other messages are cut between two lines and end with "The message was cut here." Answers of tools have their own limits; for `open` and `brief` the plugin asks Claude Code to accept up to 400,000 characters. See [What happens when an answer of open is too large?](answer-size.md)

## When something fails

- **A hook that fails never blocks the work.** The environment shows the error, and the edit or the start of the session goes on. The file is then not registered; `flowkit check` finds it.
- **The program is missing.** If `flowkit` is not on `PATH`, each hook says that it was not found and how to install it. `FLOWKIT_BIN` names another place.
- **The project is not approved.** The session gets one line with `flowkit allow` instead of the entry.
- **There is no project.** Outside a project the hooks say nothing.
- **The conversation was compacted, cleared or resumed.** The entry comes again, and FlowKit forgets which texts it had given; see [How does FlowKit avoid telling a session the same twice?](delivery.md)

## What was observed in the running program

This was observed in a real session of Claude Code 2.1.358:

- the entry at the start of a session, and the tools;
- the registration of edits, and the stop of an edit after a change from outside;
- `wait`, and the waking of an idle agent after a watched file was saved;
- subagents that carry out assignments;
- the session key that the plugin fills in, for the main agent and for a subagent, in the modes `acceptEdits` and `auto`;
- work without the plugin through the line in `AGENTS.md`;
- search by meaning with the model on the machine.

Such an observation holds for this version. Another version of Claude Code may change its messages without notice.

## What nobody has checked

- **Codex as a whole.** Nothing in its column was observed in a running Codex. It rests on the documentation of Codex and on the tests.
- **Changes of folders in Claude Code.** Its documentation does not say whether `FileChanged` is sent for a new file in a watched folder.
- **Who is woken, in the running program.** That only the sessions bound to an event are woken, and that a file registered by another session wakes them, is tested in `tests/adapters`, but was not observed live.
- **Other environments.** The server follows MCP, but no environment besides these two was tried.

If something from the first table does not happen in your environment, the commands of the shell column work there as well. Why the plugins hold so little logic of their own is explained in [Почему обёртки тонкие, а командная строка умеет всё?](../decisions/thin-wrappers.md)
