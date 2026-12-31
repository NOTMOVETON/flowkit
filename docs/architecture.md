# Architecture

For people and agents who change FlowKit itself. The exact behaviour is in the [kernel specification](design/kernel-spec.md); its [section 13](design/kernel-spec.md#13-code-layout) lists the modules. This page explains how the parts fit together and where a new one goes.

## Layers

```
 plugins/claude   plugins/codex        manifest, hooks, start scripts, one skill
        │               │
        └──────┬────────┘
               ▼
 flowkit/adapters                      cli · mcp · claude · codex · common
               │   imports only flowkit.kernel.api
               ▼
 flowkit/kernel/
   api                                 COMMANDS · dispatch · Kernel
   commands                            one module for each group of commands
   hooks                               change rules, events, bindings of sessions, waiting
   operations · programs               code of extensions: called by agents · started by a person
   sessions                            what each session received, assignments, notices
   context                             entries, skills, briefs
   state · search                      works and records · finding notes
   storage · secrets                   notes, map, links, editions · keys for the code of extensions
   project                             flowkit.yaml, instances, addresses
   extensions                          manifests, contracts, sources, approvals
   config, schema, fields, io, errors
```

An area imports only from areas below it in this picture. What a lower area must learn from a higher one reaches it through an [extension point](#extension-points). `storage`, `state`, `search` and `secrets` are used only through their `api.py`. A test holds these rules: `tests/kernel/test_kernel_architecture.py`.

`flowkit/extensions/core` is an extension like any other: all texts that every agent gets are there, not in the code.

## One command

A command is declared once, as an entry of the command table:

| Field of `Command` | Meaning |
|---|---|
| `name`, `description` | As agents and people see them |
| `arguments` | Closed JSON Schema |
| `run` | `run(kernel, session, args)`, returns a mapping |
| `audience` | `agent`, `human` or `tool` |
| `project` | `required`, `optional` or `new` |
| `positional` | Arguments the command line takes without a flag |
| `standing` | For a human command: tells whether a person allowed exactly this call for good, as for a service |

`dispatch(name, args, session=..., human=..., root=...)` finds the entry, refuses a human command without `human=True`, checks the arguments, builds a `Kernel` for the project and runs it. It returns `{"ok": True, ...}` or `{"ok": False, "error": {code, message, details}}`.

The command line, the MCP tools and the [command reference](reference/commands.md) are all made from this table, so a new command appears in each of them.

To add a command, put it into `COMMANDS` of the module of its area in `flowkit/kernel/commands`, write tests through `dispatch`, and run `scripts/gen_command_reference.py`. A new area is one more module there, named in `AREAS` of `api.py`.

A `Kernel` lives for one command. There is no state at module level, so several agents can work at the same time. A process that serves many commands, such as the MCP server, may own a `Kept` and pass it to `dispatch(..., kept=)`: the kernel leaves loaded models, parsed maps and vectors there for the next command. What has to last is in files, written under a lock of the project, and in the SQLite database of `.flowkit/`.

## Extension points

Each `Kernel` has its own registries. A commands module fills them in its optional function `setup(kernel)`. Whoever calls `dispatch` can pass one more function, `setup=`; it runs last and may replace what the others registered.

| Registry | What it holds |
|---|---|
| `kernel.services` | The services for storage, state and search. Each can be replaced as a whole |
| `kernel.state_kinds` | Kinds of state parts |
| `kernel.sources` | Kinds of extension sources |
| `kernel.service_managers` | Service managers that can keep a program running |
| `kernel.search_parts` | Document sources, retrievers, embedders, local models, the chunker, the reranker |
| `kernel.providers` | Sections of what `open` prints |
| `kernel.open_observers` | Called when an answer of `open` is ready |
| `kernel.change_observers` | Called once for each command with all changes of notes it registered |
| `kernel.rename_observers` | Called with old and new names when a note or an instance gets another one |
| `kernel.state_guards` | Context managers around every change of the state of an instance |
| `kernel.reference_sources` | Who else refers to notes, so that they are not forgotten and their editions are kept |
| `kernel.reference_rewriters` | Correct these references when an address or note changes |

The protocols behind them are named in [section 13](design/kernel-spec.md#13-code-layout) of the specification.

## Add or replace a part

**A wrapper for another environment.** If it speaks MCP and has a shell, `flowkit mcp` and the line in `AGENTS.md` are enough. For more, write a module in `flowkit/adapters` with a subclass of `Host` and name it in `HOSTS` of `flowkit/adapters/hosts.py`. `flowkit hook <name>` and `flowkit mcp <name>` then work. The defaults of `Host` fit an environment that offers nothing, so override only what yours has:

| Member | Meaning |
|---|---|
| `name` | Used on the command line and at the start of every session key |
| `hook` | Answers an event: the entry at the start, registration after an edit, watched files |
| `call_key`, `process_key` | Session key of a tool call, from the call or from the environment of the server |
| `process_folder` | The folder the server was started for |
| `fills_session_key` | The wrapper puts the key into every tool call, so no text names one; without it the entry tells the agent its key |
| `call_seconds`, `tool_meta` | How long one call may take; extra data of tools |

A hook and a tool call of the same agent must get the same key. What every environment needs belongs into `adapters/common`. The plugin itself, with its manifest and hooks, goes into `plugins/<name>`.

**An embedder.** Put a function into `kernel.search_parts.embedders`. It takes a `SearchContext` and returns an object with `id`, `dim`, `max_tokens`, `pace`, `embed_documents(texts)` and `embed_query(text)`. `pace` is a guess in seconds for one chunk, or `None`. The name of the entry is the value of `search.semantic`; a new name also has to be allowed in `flowkit/kernel/config.py`. The `id` has to change with everything that influences the vectors. An embedder that sends texts away must refuse to work unless `context.config.external` is true.

**A local model.** Add a `LocalModel` to `PRESETS` in `flowkit/kernel/search/models.py`: where its files are, their SHA-256, the licence, prefixes, pooling and the token limit. It has to be an ONNX file with a `tokenizer.json`, and anybody must be able to download it. Its key is the value of `search.model`.

**A reranker** for careful search. Set `kernel.search_parts.reranker` to a function that takes a `SearchContext` and returns an object with `id` and `scores(query, texts)`.

**A search method.** A retriever has `update`, `remove`, `waiting`, `catch_up`, `query` and `status` and is registered in `kernel.search_parts.retrievers`. The results of all retrievers are merged by rank. A hit has a `coverage`, the share of the query that the document answers; a hit that covers little counts little, so report it if the method matches single words. One that cannot be used is named in the answer and the others go on.

**The whole search**, storage or state. Set `kernel.services.search` to a function that opens your service. The protocol is `SearchService` in `flowkit/kernel/search/api.py`; storage and state have theirs in the same way. A replacement has to keep the [file formats](reference/formats.md), because git and the hooks read these files too.

**A kind of state.** Derive a class from `Kind` in `flowkit/kernel/state/api.py` and register it with `kernel.state_kinds["<name>"] = ...`. Manifests may then use `kind: <name>`. `validate` and `commit` are required. The attributes say what else such a part can do, and the defaults fit one plain document:

| Attribute | Meaning |
|---|---|
| `form` | What a manifest says about the part: the field with the contract, whether fields can be described, a name to include it by, the usual file |
| `record` | What one record is called, if the part consists of records |
| `nested` | Whether a dot in a field name leads into inner mappings |
| `removable` | Whether `set --remove` may delete a record |
| `references` | Fields with references to notes. They keep notes from being forgotten and are corrected with them |
| `closes` | Whether records are works: opened with a skill, ordered, closed into the archive |
| `merging` | How git versions and concurrent changes are merged |
| `listed` | Whether entries list the records, chosen by `overview` |

**A source of extensions.** Write a class with `name`, `accepts(source)` and `fetch(source, base, extension_id)`, a context manager that provides a folder, and pass an object to `kernel.sources.register`. It is asked before the present ones. Checking, copying and approving stay the same for all sources.

**A service manager.** Write a class with `name`, `available()`, `enable(service)`, `disable(id)` and `enabled(id)`, the protocol `ServiceManager` in `flowkit/kernel/programs/services.py`, and add an object to `kernel.service_managers`. The first one that is available is used.

`tests/kernel/test_kernel_replacement.py` and `tests/adapters/test_adapter_new_host.py` do most of this and are good examples to start from.

## What the kernel never leaves to a wrapper

- Commands for people need `human=True`, which a wrapper may give only for a person in an interactive terminal.
- A project gives no texts to agents before it is approved, and code does not run before it is approved.
- Paths of projects and extensions are checked after links are followed.
- Operations run in a process of their own with an empty environment. This keeps mistakes apart; it is not a sandbox against hostile code, which is why a person approves it.

## Tests

```sh
export FLOWKIT_HOME=$(mktemp -d)
uv run --project . --locked pytest tests/kernel tests/adapters tests/extensions tests/docs
```

| Folder | What it covers |
|---|---|
| `tests/kernel` | Every command through `dispatch` in a temporary project, and units, one folder for each area |
| `tests/adapters` | Command line, MCP server, hooks and plugins against the documented messages of the environments |
| `tests/extensions` | The bundled and example extensions |
| `tests/docs` | The examples and links of the documents, and that the command reference is up to date |

Set `FLOWKIT_HOME` before anything of FlowKit runs, also in scripts: without it approvals and installed extensions of the real user are changed. Tests use neither the network nor the real Claude Code and Codex.
