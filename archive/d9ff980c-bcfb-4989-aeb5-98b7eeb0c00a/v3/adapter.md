---
id: d9ff980c-bcfb-4989-aeb5-98b7eeb0c00a
type: core.note@0.3.9
version: 3
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: e233b9d3-48b4-4d3b-a7a2-3d374da4614a
    version: 1
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 0dafe11c-7b5e-45ab-8b77-4632de962fb2
    version: 27
- relation: core.based_on@0.3.0
  target:
    id: d9ff980c-bcfb-4989-aeb5-98b7eeb0c00a
    kind: note
    version: 1
- relation: core.based_on@0.3.0
  target:
    id: d9ff980c-bcfb-4989-aeb5-98b7eeb0c00a
    kind: note
    version: 2
---
# How does Codex reach an installed FlowKit project?

Codex loads one local plugin. The plugin connects trusted lifecycle events and a local stdio MCP server to the same engine as the other clients. FlowKit extensions remain independent packages. Adding an extension or selecting another version in a project does not require installing a new Codex plugin.

## Install and activate

Use a local marketplace built for the target operating system and Python interpreter. From a checkout with `uv` and `codex` on your path, run `./scripts/install-codex.sh`. The installer stages a marketplace under `$XDG_DATA_HOME/flowkit/marketplaces/flowkit-local` (default `~/.local/share/flowkit/marketplaces/flowkit-local`). It can refresh an intact generated marketplace and refuses to overwrite a modified copy.

For manual installation, `flowkit-codex stage DIRECTORY` creates a clean marketplace containing the plugin, engine and Python dependencies. Use `--refresh` on a later build. Register the staged directory with `codex plugin marketplace add DIRECTORY` and install with `codex plugin add flowkit@flowkit-local`. Codex loads its cached copy. Restart the client after changing the installation and review the hooks via `/hooks`. Open a new conversation after approval.

The generated launcher uses the base Python interpreter selected during staging. Keep that interpreter installed. It can run independently of the checkout and its development environment. Rebuild the marketplace on the target machine after changing interpreter or platform. The raw source launcher under `plugins/flowkit` expects a separately installed `flowkit-codex` command.

Run `flowkit-codex activate PROJECT` for each trusted project root containing `flowkit.yaml`. The adapter keeps canonical root approvals and thread bindings outside the checkout under `$XDG_CONFIG_HOME/flowkit/codex`, defaulting to `~/.config/flowkit/codex`. Activation never grants trust to executable operations or access to external files. Use `flowkit-codex deactivate PROJECT` to revoke access. An installed plugin can advertise tools outside approved projects, but it must not emit project context there. Remove it with `codex plugin remove flowkit@flowkit-local`. Project files and engine state remain in place.

## Session boundaries

1. On a trusted main-thread `SessionStart`, use the event working directory to discover the nearest project. Require that exact root to be active. A nested inactive project must not fall through to an active ancestor. An unrelated directory receives no context or project writes. Return the initial context via `hookSpecificOutput.additionalContext`, with the event name in `hookEventName`. Automatic entry performs no extension operation.
2. On `SubagentStart`, use the child identifier. Give the worker a way to open its assignment. Do not copy the main thread’s entry or history into the worker bootstrap. The agent environment controls whether prior conversation is forked and launches the worker. Use an explicit assignment binding. Never infer a worker's assignment from startup order.
3. On main-thread `resume`, `clear` and `compact` startup events, forget that thread's delivery history and send a complete entry. Preserve assignments and other threads. Child resumes can skip startup hooks. Request an explicit full open when the host might have discarded context.
4. If hooks are unavailable, open an activated project by supplying its absolute path to the MCP adapter. Use `flowkit_identity` to learn the acting thread. When the host does not supply a thread ID, use an isolated fallback binding. Never borrow the most recent session, scan transcripts or select a project from the plugin process's working directory.

## Transport

The adapter exposes the engine's tool catalog through a newline-delimited JSON-RPC server. Map a dotted operation to `flowkit_` followed by its name with dots replaced by underscores. Administrative actions, including activation and code trust, stay outside MCP. Reserve standard output for protocol messages. Keep transport errors distinct from tool failures. Return agent-facing text and the structured result, including a confirmed mutation receipt when applicable. Invalid input must not expose stack traces. Acknowledge a delivery only after successful output. A failed write must leave the context available. If the host truncates a response after receiving it, request the full context again.

Codex CLI 0.179.0 supplies `_meta.threadId` and `_meta.sessionId` for normal model tool calls. Descendants can share the session ID. Use the thread identity for delivery and assignment ownership. The main thread corresponds to `SessionStart.session_id` and a worker to `SubagentStart.agent_id`. These host fields are version-specific. Other clients can omit them.

For an extension operation the model calls `flowkit_call`. For delegation the caller asks the host to launch a worker, uses the returned worker ID as `child_session` in `flowkit_assignments_create`, and sends the resulting assignment ID to that worker. The worker calls `flowkit_open` with that ID. A worker that delegates again also sends the current `parent_id` to FlowKit. A child should wait for its assignment if it started before registration finished.

## Keep approvals separate

The host decides whether each tool call may proceed. Interactive users can review a requested write in Codex. In an unattended run, an approval policy that prevents prompts can block the write before FlowKit receives it. Project activation and package trust still apply independently.

The [native integration test](../../../../tests/engine/test_codex_host.py) uses a disposable Codex profile with `agents.max_depth=2` and grants for specific tools. For example, the following [per-tool setting](https://learn.chatgpt.com/docs/config-file/config-reference) permits the creation of assignments in that profile. Apply a setting of this kind only if the owner wants it to cover all projects using this plugin in the profile.

```toml
[plugins."flowkit@flowkit-local".mcp_servers.flowkit.tools.flowkit_assignments_create]
approval_mode = "approve"
```

Completing an assignment requires a separate `flowkit_assignments_complete` tool call. Executing extension code uses `flowkit_call`. The latter can invoke any operation of a separately trusted release in the active project. The installer leaves these tool approval choices to the owner. A successful operation returns a receipt through the tool itself.

## Acceptance and references

Run the [adapter cases](../../../../examples/engine/adapter-cases.yaml) in a disposable profile with both the OS home and Codex home isolated. Check installation, the cached copy, manual activation and revocation, project entry from a nested directory, unrelated directories, subagent separation, context recovery, a successful MCP tool call, malformed input, removal and preserved project data. Use a loopback model fixture to observe actual host delivery without sending any project text to a model service. Record which client and installation route were tested. A standalone hook test establishes its output shape only.

[Plugin packaging](https://developers.openai.com/plugins/build/plugins) and [hook review](https://learn.chatgpt.com/docs/hooks) describe the host controls. The [tool-call implementation](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/core/src/mcp_tool_call.rs#L705-L716) and [hook runtime](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/core/src/hook_runtime.rs#L143-L207) describe this Codex release. The MCP standard defines [lifecycle negotiation](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle), [stdio](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) and [tool results](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).
