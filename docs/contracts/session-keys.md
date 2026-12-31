# Which key does a session have?

A session key is the name under which FlowKit remembers what one conversation has received, seen and claimed. In Claude Code and Codex the plugin supplies it. In a shell it is `--session`, else `FLOWKIT_SESSION`, else a key derived from the surrounding Claude Code session or terminal. If nothing of this is there, all commands of the user share one key, and `open` warns. Every conversation, and every subagent, needs a key of its own, the same one for all its commands.

A key is a text of 1 to 256 printable characters without spaces. It is no secret and proves nothing: whoever gives a key acts as that session. [What a session is](../concepts/session.md) explains what is kept under it.

## In a shell

The first source that gives something decides:

| Order | Source | Key |
|---|---|---|
| 1 | `--session <key>` | The given text, also an empty one, which is refused |
| 2 | Variable `FLOWKIT_SESSION`, if not empty | Its value |
| 3 | Variable `CLAUDE_CODE_SESSION_ID`, which Claude Code sets in its shells | `claude:<session id>`, the same key as that of the tools of the main agent |
| 4 | The terminal | `terminal:<process id>-<start time>` of the first process of the terminal session. All commands in one terminal window share it, also in pipes |
| 5 | Nothing of this | `user:<user id>`, shared by all such commands of the user in the project |

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
-->

Two conversations with different keys do not disturb each other. Each gets the project entry before its first instance:

<!-- run -->
```sh
flowkit open robotics --session research | grep '^# '
flowkit open robotics --session review | grep '^# '
flowkit open robotics --session review | grep '^# '
```

<!-- output -->
```
# Working with FlowKit
# Project
# robotics
# Working with FlowKit
# Project
# robotics
# robotics
```

A malformed key is refused before the command does anything:

<!-- run: fails -->
```sh
flowkit open robotics --session "мой ключ"
```

<!-- output -->
```
error:
  code: invalid_session
  message: Supply a session key of 1 to 256 visible characters.
  details: {}
```

The order also tells where a key comes from that nobody expected. `FLOWKIT_SESSION` in a profile of the shell gives all terminals one key. An agent whose tool calls have no terminal and no variable falls to the last line of the table: it shares its memory with every other agent of that kind. `open` then writes to standard error:

```
flowkit: no --session was given, so texts that any conversation received under the shared key user:1000 are left out. Pass --session KEY, or --full to get everything.
```

## As a tool

For a call to the [MCP server](mcp-server.md) the first of these counts:

1. With `flowkit mcp codex`: the thread that Codex attaches to the call, as `codex:<thread>`.
2. The argument `_session`.
3. With `flowkit mcp claude`: `CLAUDE_CODE_SESSION_ID` of the process that runs the server, as `claude:<session id>`.
4. `FLOWKIT_SESSION` of this process.
5. A random key `mcp:<uuid>` for the connection.

| Environment | Main agent | Subagent |
|---|---|---|
| Claude Code with the plugin | `claude:<session id>` | `claude:<session id>:<agent id>` |
| Codex with the plugin | `codex:<thread>` | `codex:<agent id>` |

In Claude Code a hook writes `_session` into every call of a FlowKit tool. It also replaces a value that the agent put there, and the agent never sees a key. This is needed because the server outlives a conversation: after `/clear` its own variable still names the old one. In Codex the text at the start of a session or subagent names the key, and the agent passes it as `_session`. The behaviour in Codex follows its documented messages and has not been checked in a running Codex.

An agent never invents `_session`. If it was told no key, it leaves the argument out.

## A subagent needs a key of its own

With the key of its caller a subagent would miss every text the caller has already read, and the two would count as one in everything that is compared between sessions. As tools the plugins take care of this. In a shell they cannot: the shell of a Claude Code subagent carries the variable of the whole session, so FlowKit cannot tell the two apart. A subagent that uses the command line passes `--session` with a key of its own, the one its caller chose for the [assignment](assignments.md) if there is such a key.

A [program](programs.md) gets a key from FlowKit when it is started and uses it for its commands.

## Which commands use the key

| Commands | For what |
|---|---|
| `open`, `reset`, `ack` | [Which texts were received](delivery.md) |
| `state`, `set`, `reopen`, `move` | Which values the session has seen, so that it [does not overwrite](set-state.md) newer ones |
| `follow`, `unfollow`, `watchlist`, `wait`, `changed` | [What the session is bound to](bindings.md) and has been told |
| `check`, `register`, `accept`, `revert` | [Whose edit it is](change-detection.md) |
| `assignments.*`, `call` | Who gave or claimed an [assignment](assignments.md) |
| `brief` | Only checks that the key is well formed |

Commands that only read the project, such as `map`, `search` and `status`, give the same answer to every session. Some of them do not even look whether the key is well formed.

## A new conversation under an old key

A new conversation should have a new key. If the old one cannot be avoided, for example in the same terminal, `flowkit reset` makes `open` give all texts again. It does not make the session new. These things stay with the key:

- the values of works that it has seen, so `set` may accept a change on the basis of a value only the former conversation knew;
- the notes and works it is bound to, and what it has been told of them;
- the decision which edits were made outside the session;
- assignments it has given or claimed.

They are kept for each project separately, in `.flowkit` on this machine. The same key in another project or on another machine is a new session.

## What goes wrong with a shared key

| Sign | Cause |
|---|---|
| `open <instance>` begins without `# Working with FlowKit`, and the agent does not know the rules of FlowKit | Another conversation received them under this key |
| `check` does not call an edit `outside` although somebody else made it | It was first seen under this key |
| A session hears of changes to notes it never opened | The other conversation is bound to them |

`flowkit open --full` gives the missing texts at once. After that both conversations should pass keys of their own.

## Refusals

`invalid_session` is the only code about the key itself. The command has done nothing, and the call may be repeated with a correct key. A key that is well formed but wrong is never noticed: FlowKit cannot know which conversation is speaking.

To see a mix-up, run `flowkit open <instance> --json` with a key that was never used. `delivered` must begin with `context:core:0`. If it does not, the command has received another key than you think.
