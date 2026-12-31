# How do the commands behave as MCP tools?

`flowkit mcp` offers every command for agents as one MCP tool with the same arguments, the same checks and the same refusals as in a shell. `flowkit mcp claude` and `flowkit mcp codex` add what these environments need; the plugins start them. The server runs every call in a thread of its own, confirms a text only after its answer was written, and stops a command that the client cancels. Commands that only a person may run are not among the tools and cannot be reached under any name.

What this note says about `flowkit mcp codex` follows the documentation of Codex and is covered by tests. It was not checked in a running Codex.

## Names and arguments

A tool is named `flowkit_` and the command with `_` in place of dots and dashes: `assignments.create` is `flowkit_assignments_create`, `setup-git` is `flowkit_setup_git`. Texts of FlowKit name commands as in a shell; the tool is meant. There are 49 tools.

The input schema is that of the command with two more fields:

| Field | Meaning |
|---|---|
| `project_root` | Absolute path of the project, or of a folder inside it. Needed when the session was not started in the project |
| `_session` | The [session key](session-keys.md). The plugin fills it in; an agent passes it only if FlowKit gave it a key |

Values are JSON, so nothing is read as YAML. An unknown argument or a wrong type is refused with `schema_validation`.

## A call and its answer

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
-->

The server speaks JSON-RPC 2.0 over standard input and output, one message on each line:

<!-- run -->
```sh
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"flowkit_map","arguments":{"instance":"robotics"}}}' \
  | flowkit mcp
```

<!-- output -->
```
{"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": "instance: robotics\nfolder: robotics\nfolders: []\nfiles: []"}], "isError": false}}
```

An answer is one text: the field `text` where the command gives one, else its fields as YAML. A refusal by the kernel is an ordinary result with `isError: true`, so the agent reads the message and can act on it:

<!-- run -->
```sh
echo '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"flowkit_map","arguments":{"instance":"nowhere"}}}' \
  | flowkit mcp
```

<!-- output -->
```
{"jsonrpc": "2.0", "id": 2, "result": {"content": [{"type": "text", "text": "unknown_instance: No instance has the address 'nowhere'.\naddress: nowhere\nknown:\n- robotics"}], "isError": true}}
```

A command for people is not refused in this way. For the protocol the tool does not exist:

<!-- run -->
```sh
echo '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"flowkit_allow","arguments":{}}}' | flowkit mcp
```

<!-- output -->
```
{"jsonrpc": "2.0", "id": 3, "error": {"code": -32602, "message": "Unknown tool: flowkit_allow"}}
```

| Protocol error | When |
|---|---|
| -32700 | The line is no JSON, or an object in it has a key twice |
| -32600 | The message is no valid request |
| -32601 | Unknown method. Known are `initialize`, `ping`, `tools/list` and `tools/call` |
| -32602 | Malformed parameters or an unknown tool |
| -32603 | An unexpected failure inside a command. The connection goes on |

The server supports the protocol versions 2025-11-25, 2025-06-18, 2025-03-26 and 2024-11-05. To a client that asks for another it offers the first. The list of tools does not change while the server runs. Whatever other code prints goes to standard error and cannot disturb the protocol.

## Which project

| Server | Without `project_root` |
|---|---|
| `flowkit mcp` | The project the session is bound to, else that of the folder the process was started in |
| `flowkit mcp claude` | The project the session is bound to, else that of the folder of the Claude Code project |
| `flowkit mcp codex` | The project the session is bound to. The folder of the process does not count, because Codex may start the server in the folder of the plugin (not checked live) |

If none of these gives a project, the answer is `project_required`. A session is bound to the first approved project it uses, and stays there. A `project_root` in another project is refused with `project_mismatch`, so that a subagent or a wrong path does not mix two projects in one conversation. An unapproved project is not bound; the answer is `project_not_approved`. A relative path is refused with `invalid_path`, a folder without a project above it with `project_not_found`.

`open` gets the working folder of the session as `cwd` if the agent does not pass one. So [repository rules](entries.md) that the environment has read by itself are not repeated.

## Several calls at once

Each `tools/call` runs in its own thread. A `wait` that lasts half an hour holds up no other call. Two things follow:

- **Answers come in the order in which they are ready.** A client matches them by `id`.
- **Calls that belong together must wait for each other.** If a client sends `register` and a `search` for the new note at the same time, the search may be first. Commands that change the same project take turns, but their order is not promised.

`open`, `wait` and `changed` are [confirmed](delivery.md) after the answer was written and flushed, together with the writing. The next call sees this confirmation: two `open` one after the other never repeat a text because the second was too quick. If the client is gone or has cancelled the call, there is no confirmation, and the text comes again. The token is not shown in the answer.

## Cancelling

After `notifications/cancelled` with the id of a call the command stops at the next point where it can do so, and its answer is dropped. What a cancelled `open` or `wait` would have told comes with the next one. A command that was already writing finishes the step it is in, so a cancelled call that changes something may have changed it: look before you repeat it. A cancelled `index` keeps [what it has computed](search-index.md).

When the input ends, calls that are still running get up to 10 seconds to finish.

## Time limits

An environment that ends long calls would throw the answer away. The server knows the limit and ends two commands before it:

| Server | Limit of the environment | `wait` and `index` end after at most |
|---|---|---|
| `flowkit mcp claude` | 1800 s | 1790 s |
| `flowkit mcp codex` | 60 s, not checked live | 50 s |
| `flowkit mcp` | not known | the server sets no limit; `wait` has [its own](waiting.md) |

For `wait` this caps `timeout`, for `index` it caps `seconds`. A `wait` that ends like this says that nothing happened, and its description tells the agent to call it again; events in between are not lost, because [they are kept](waiting.md). `index` continues where it stopped at the next call. Other commands are not shortened. An operation of an extension that runs longer than the environment allows is therefore lost for the agent, although it goes on; [operations](operation-call.md) have a time limit of their own.

## Hints for the client

A client may use the annotations of a tool to decide whether to ask the person:

| Annotation | Tools |
|---|---|
| `readOnlyHint: true` | `status`, `extensions`, `validate`, `brief`, `read`, `map`, `types`, `links`, `problems`, `state`, `rules`, `assignments.get`, `assignments.resume`, `assignments.attachment`, `search`, `secrets`, `programs` |
| `readOnlyHint: false`, `destructiveHint: false`, `openWorldHint: false` | `open`, `reset`, `ack`, `check`, `register`, `link`, `assignments.create`, `assignments.complete`, `assignments.problem`, `watchlist`, `follow` |
| none | All others, for example `call`, `set`, `revert`, `forget` |

These are hints about the project. "Read only" does not mean that no file in `.flowkit` is written: `search` brings its index up to date. For Claude Code `open` is also marked to be loaded from the beginning, and `open` and `brief` may give up to 400,000 characters without being moved to a file.

## How to detect a violation

`tools/list` must give 49 tools and none for a command that `flowkit help <command>` marks as one for a person, nor for `note-status` and `merge-file`, which programs call. The text of a tool must equal what the shell prints for the same arguments and key. A broken line of output, an answer to a cancelled call, a token in an answer, or a second call that waits for a running `wait` is a defect.
