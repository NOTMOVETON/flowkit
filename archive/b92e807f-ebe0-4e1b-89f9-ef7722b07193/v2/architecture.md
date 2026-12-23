---
id: b92e807f-ebe0-4e1b-89f9-ef7722b07193
type: core.note@0.3.9
version: 2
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
    id: b92e807f-ebe0-4e1b-89f9-ef7722b07193
    kind: note
    version: 1
---
# Which component owns each step of a request?

A project marker, a host identity and an operation are the three inputs to the [engine boundary](api.md). All paths below start at the selected project unless an owner-approved external file is explicitly named.

```text
Codex plugin or local client
└── Engine request
    ├── Locate the nearest manifest and validate the session and arguments
    ├── Load exact packages and project bindings
    └── Dispatch one operation
        ├── Resolve a route and assemble a reader's instructions
        ├── Record an assignment, a correction or a result
        ├── Run a registered handler and commit a checked state change
        └── Read, save or search versioned notes
```

## Find the implementation

| Component | Source and entry point |
|---|---|
| Client boundary | [Engine catalog and dispatch](../../../../flowkit/engine/api.py), [local administration](../../../../flowkit/engine/cli.py) |
| Releases | [Package snapshots](../../../../flowkit/engine/packages/distribution.py), [project selection](../../../../flowkit/engine/packages/project.py), [owner approvals](../../../../flowkit/engine/packages/grants.py) |
| Context | [Routes](../../../../flowkit/engine/context/routing.py), [ordered assemblies](../../../../flowkit/engine/context/parts.py), [reader-specific output](../../../../flowkit/engine/context/render.py) |
| Collaboration | [Delivery history](../../../../flowkit/engine/services/delivery.py), [assignments](../../../../flowkit/engine/services/assignments.py), [file transfer](../../../../flowkit/engine/services/attachments.py) |
| Executable extensions | [State and receipts](../../../../flowkit/engine/services/operations.py), [handler process](../../../../flowkit/engine/services/handler.py) |
| Knowledge | [Note publication](../../../../flowkit/engine/knowledge/store.py), [scoped retrieval](../../../../flowkit/engine/knowledge/retrieval.py) |
| Built-in starter | [Core entry and skill declarations](../../../../flowkit/engine/bundled/core-1.0.0/extension.yaml) |
| Codex | [Plugin manifest](../../../../plugins/flowkit/plugin.json), [staging](../../../../flowkit/codex/stage.py), [hooks](../../../../flowkit/codex/hooks.py), [MCP transport](../../../../flowkit/codex/mcp.py) |

## Keep the engine independent of the client

The [Codex adapter](adapter.md) translates host metadata and delivers text. A direct client can use the same operations with an explicit session key. Neither client decides which handler to execute by supplying a filesystem path. The engine exposes the validated tool catalog. Installation, changing package selection, granting code trust and authorizing an external directory stay in owner-operated administrative commands.

## Resolve two kinds of context

[Project entry](context.md) starts with the configured root instances and map. Direct selection can skip intermediate navigation commands. Only the chosen space supplies local space instructions. A standalone project requires no wiki. Nested addresses are routing data. An extension supplies domain navigation and declares the context for each skill. A caller sees the contract of a linked skill. Executing it can expose further choices.

For delegated work, the host binds a separate session to an [assignment](sessions.md). The engine computes the selected route's explicit delegate context, the actual input values and the execution instructions. It does not import the calling conversation. A worker can request additional permitted material. The host must also avoid forking unrelated history if isolation matters.

## Persistence and failure boundaries

- A [package](packages.md) is a validated immutable snapshot of a source directory. Verify the selected digest before use. Detect incompatible versions on load or selection. Installing a version leaves existing selections untouched.
- The project keeps visible instructions and note editions in UTF-8 Markdown and YAML. Use no-follow reads, bounded input, one writer at a time and atomic replacement for engine-owned files. An operation that fails before publication must not expose a partial edition.
- A local SQLite store holds assignment records, delivery acknowledgments, revisioned instance state and operation receipts. The operation's proposed state and its receipt commit in one transaction. Committing a [note](knowledge.md) and committing an operation are separate actions.
- Handlers run only after an explicit grant for that project and release. Their input and output are data. The operating system still governs their access. Extension authors must design recovery for external effects themselves.
- A lost reply can be replayed with the original request key. Return a conflict when the effect differs. A session reset changes delivery history only. It never rewrites another actor's assignment or note.

Scope to a local machine with regular files, advisory locks and atomic directory entries. A project under an untrusted operating system account, a distributed filesystem with weaker guarantees or a remote multi-user service requires additional isolation. See [the scenarios](scenarios.md) for the corresponding checks.

The project manifest, referenced Markdown, `notes/` and `.flowkit/engine/` together describe the local project. Installed snapshots live in `.flowkit/engine/packages/`. Working state and receipts live in `.flowkit/engine/store.sqlite3`. Preserve them together for a complete backup with writers stopped. To share a clean example, distribute the configuration and package sources separately from private session and assignment data.
