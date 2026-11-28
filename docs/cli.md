---
id: b2f8c205-758d-4af0-9227-371b4b72d32b
relations: []
type: core.note@0.1.5
version: 5
---

# FlowKit command line

- [Everyday commands](#everyday-commands)
- [Project sections and sources](#project-sections-and-sources)
- [Calling an operation](#calling-an-operation)
- [Tracing](#tracing)
- [Workspace instruction report](#workspace-instruction-report)
- [Operation reference](#operation-reference)

## Everyday commands

`flowkit [--workspace DIR] COMMAND` uses the current directory by default. Put global flags before the command. Paths in CLI arguments are relative to the shell's current directory unless a command specifies a different base.

| Command | What it does |
| --- | --- |
| `flowkit --version` | Print the CLI version. |
| `flowkit --help`, `flowkit COMMAND --help` | Show help. |
| `flowkit init DIR` | Initialize a workspace with `core@0.1.5` and the archived versions `core@0.1.1`, `core@0.1.2`, `core@0.1.3`, and `core@0.1.4` for pinned references. |
| `flowkit guide [runs\|workspaces\|materials]` | Read the built-in instructions or the selected bundled reference. |
| `flowkit install PATH [--request-id ID]` | Install a package from a directory containing `extension.yaml`. |
| `flowkit create EXTENSION ID PATH [--project PATH] [--request-id ID]` | Create a new directory for an instance of an installed extension and register it. |
| `flowkit register PATH [--request-id ID]` | Register an existing instance from the path to `instance.yaml` or its directory. |
| `flowkit instances` | List registered instances with their extension IDs and directories. |
| `flowkit context INSTANCE` | Read a concise project overview with separate work, runs, plans, capabilities, source catalog, and detail commands. |
| `flowkit context INSTANCE --section SECTION` | Read one full section: `project`, `instructions`, `skills`, `connections`, `work`, `plans`, `runs`, or `materials`. |
| `flowkit context INSTANCE --source SOURCE` | Read the exact text of a permitted source ID returned in the instance catalog. |
| `flowkit context INSTANCE --skill SKILL` | Get the instructions and contract for a skill in the instance. |
| `flowkit context INSTANCE --for place [--role ROLE] [--type TYPE]` | Get publishing rules, layout, a command template, and optional instructions for a specific material type. |
| `flowkit state INSTANCE [ROLE ...]` | Read project documents by role. The default role is `active`. |
| `flowkit state INSTANCE --save CHANGES.yaml [--request-id ID]` | Save a coordinated set of state and roadmap changes. |
| `flowkit start INSTANCE SKILL [--input TEXT \| --input-file PATH] [--request-id ID]` | Create a run and return its ID and revision. |
| `flowkit delegate RUN ALIAS --revision N [--input TEXT \| --input-file PATH] [--request-id ID]` | Create a child run by alias and return a command for the worker. |
| `flowkit resume RUN` | Read the context needed to resume a run by ID. |
| `flowkit finish RUN --revision N [--result TEXT \| --result-file PATH] [--request-id ID]` | Finish a run with a result using its current revision. |
| `flowkit place INSTANCE SOURCE --to RELPATH [--role ROLE] [--type TYPE] [--metadata FILE.yaml] [--request-id ID]` | Publish Markdown from `SOURCE` to a path relative to the instance directory. Returns an exact reference. |
| `flowkit read INSTANCE ID@VERSION` | Read an exact note version in an instance. |
| `flowkit graph INSTANCE ID@VERSION [--direction outgoing\|incoming\|both] [--relation RELATION]` | Find links to and from an exact note version. |
| `flowkit trace ID [--details]` | Read the local trace tree. `--details` includes arguments and the saved response. |
| `flowkit operations` | List operations and their required and optional fields. |
| `flowkit schema NAME` | Print the `extension`, `instance`, `material`, or `run` schema. |
| `flowkit call OPERATION [--args YAML \| --args @FILE] [--request-id ID]` | Call an operation directly. |

Pass the exact `name@version` as `EXTENSION`. With `--project`, you can supply a project path for the instance template. The project path defaults to the instance directory. See [instance templates](extension.md#instance-templates).

The canonical FlowKit skill and `flowkit guide` include the basic operating instructions. Read additional reference topics through `flowkit guide runs`, `flowkit guide workspaces`, and `flowkit guide materials`. Use `flowkit instances` to discover registered instances, then `flowkit context INSTANCE` to load the selected project. FlowKit supplies its instructions and project context through these commands; agents do not need to inspect `.flowkit/` or open instruction source paths. See [workspace views](workspace.md#two-levels-of-state) for the files exported for users.

## Project sections and sources

The default overview keeps project work, runtime runs, and roadmap items distinct. Limited lists report total/shown and provide the full section command. Use `--section project` for declared context documents, `--section instructions` for ordered general instructions, and `--skill SKILL` for a selected skill's complete instructions and contract.

Ordinary skill and run context and `context INSTANCE --section project` render structured state, map, and roadmap documents identified by layout roles as bounded deterministic text views of the same captured document snapshot. These views preserve record IDs and exact references, report how much is shown, and provide existing source/detail commands. Malformed known documents produce a clear error and a source query instead of an automatic raw YAML dump. Assignment text, applicable instructions, and user project narrative remain exact. Each resume captures current project files; its text views use the capture for that response. Later detail/source queries and `--full-context` capture current files again; historical captured text remains in the trace.

```bash
flowkit context portal
flowkit context portal --section work
flowkit context portal --section plans
flowkit context portal --section instructions
flowkit context portal --source 'SOURCE copied from the returned catalog'
```

`--section` and `--source` are mutually exclusive and cannot be combined with `--skill` or `--for`. A source selector accepts only an ID from the effective catalog, not an arbitrary filesystem path. Missing, empty, unreadable, and partially shown sources have different meanings. Known work/plan fields receive concise templates; arbitrary documents remain accessible in full. `roadmap.context` selects by order and saved work, without computing semantic readiness or dependency priority. `material.list` covers workspace-store revisions; it is not a complete map/archive inventory.

## Calling an operation

The `--args` flag accepts a YAML mapping. For longer requests, use `--args @request.yaml`. A call without arguments uses an empty mapping.

Commands and direct operation calls return readable Markdown by default. Context includes the applicable instruction text, contract, assignment, project information, and available next operations; mutations return a concise receipt with identities, current revisions/status, and a next command. Read operations preserve exact material versions and graph endpoints. Errors explain the failed action and cause and return a nonzero exit code.

Put `--format yaml` before the command for structured output in the `ok: true` and `result` envelope; errors use `ok: false` and `error`. Put `--full-context` before the command to request diagnostic YAML, including the saved run record and configuration details where supported. Scripts that parse responses must explicitly request YAML; scripts that need the current run revision can read `run.get`. See the [response contract](../process/knowledge/system/contracts/Agent%20responses.md).

```bash
flowkit --workspace "$demo" call run.list --args '{instance: retry-demo}'
flowkit --workspace "$demo" call run.checkpoint --args @checkpoint.yaml --request-id retry-demo-checkpoint
```

```yaml
run: <run ID>
revision: 1
note: The check is complete. Review the model's scope and report the findings.
```

Use the current `revision` when changing a run. Keep the request ID in case you need to retry a successful write after losing the response. A retry with the same ID and arguments returns the saved result. Using the same ID with different arguments raises an error.

See [saving project state](workspace.md#saving-project-state).

Set the child-run depth limit in the [workspace's flowkit.yaml](workspace.md#two-levels-of-state).

## Tracing

Tracing is off by default. Put `--trace` before the command. The response includes a `trace_id`. Use `--trace-parent ID` for the next call in the chain. It also enables recording. Use the optional `--actor NAME` to label the worker with a name you choose. When you start a run with tracing enabled, the returned resume command already includes `--trace-parent`.

```bash
flowkit --workspace "$demo" --trace --actor coordinator context retry-demo
flowkit trace '<trace_id>'
flowkit trace '<trace_id>' --details
```

On Linux, FlowKit stores traces in `$XDG_STATE_HOME/flowkit/trace.sqlite3` or in `~/.local/state/flowkit/trace.sqlite3` if `XDG_STATE_HOME` is unset. Traces are local and may include the full context that FlowKit returned, including inputs, results, and instructions.

## Workspace instruction report

The `instruction_report` setting in `flowkit.yaml` turns on automatic tracing for the workspace.

```yaml
instruction_report: ../flowkit-instructions.md
```

Use a `.md` path. Relative paths start at the workspace root, so this example writes the report alongside the workspace directory. FlowKit overwrites the Markdown file with the workspace's call tree after each recorded CLI operation. The newest root appears first, with its child calls in recorded order.

When an operation names a run, FlowKit nests the call under the trace that started or delegated that run. If the run has no recorded origin, the first successfully traced `run.context` serves as the origin for future calls. Use `--trace-parent ID` to specify the parent explicitly.

Each call shows the `flowkit` command with collapsible sections for the full recorded operation arguments and the exact printed output when recorded: readable Markdown by default, or YAML when explicitly requested. Older entries without captured printed output show their saved structured response instead. Input files such as `--input-file`, `--result-file`, and `--args @FILE` also appear with their contents at the time of the call. The same entry shows the instruction layers and context views actually delivered to the agent in collapsible sections, followed by links to available source files. A bounded semantic view of a structured snapshot is recorded as delivered; its unprinted raw YAML is not presented as an instruction layer. New entries use the original CLI arguments. Older traces may show an equivalent command reconstructed from the recorded operation and its arguments. The report keeps the returned text even if a linked source file changes later. Package installs record the verified original directory separately from immutable package content; reinstalling identical package bytes can restore that locator. Reports link to the original source while its resource matches the installed snapshot. If the original moved, disappeared, changed, or differs from the captured instruction, the link explicitly identifies the installed snapshot instead. Bundled core links resolve to its actual canonical or archived source directory.

## Operation reference

The fields below match `flowkit operations`. Individual operations may also require exactly one source, owner, or way to supply input.

| Operation | Required fields | Optional fields | What it does |
| --- | --- | --- | --- |
| `guide.get` | — | `topic` | Read the bundled FlowKit instructions, or the `runs`, `workspaces`, or `materials` reference. |
| `extension.install` | `path` | — | Save a package snapshot under its exact `name@version` ID. |
| `extension.list` | — | — | List installed versions. |
| `extension.describe` | `extension` | `parameters`, `skill` | Get descriptions of all skills or of a selected skill. |
| `instance.create` | `extension`, `id`, `path` | `project` | Create and register an instance from an installed package. |
| `instance.register` | `path` | — | Associate an instance ID with its configuration on disk. |
| `instance.list` | — | — | List registered instance IDs, extension IDs, and directories. |
| `instance.context` | `instance` | `section`, `source` | Read the project overview, one full section, or one exact declared source. |
| `state.read` | `instance` | `roles` | Get documents and their current digests. |
| `state.save` | `instance`, `documents` | — | Save documents after checking the original digests. |
| `roadmap.context` | `instance`, `entry` | `work`, `mode` | Read the current or next plan item. Use `mode: resume` by default and `mode: next` for the next item. |
| `placement.context` | `instance` | `role`, `type` | Get placement context and, if a type is supplied, its description and instructions. |
| `connection.describe` | `connection` | `instance`, `run`, `skill`, `caller_skill` | Get the contract and caller instructions by alias in the scope of an instance or run. |
| `skill.context` | `skill` | `run`, `instance`, `connection`, `extension`, `parameters`, `input`, `input_file`, `materials`, `caller_skill` | Get skill instructions, contract, input, and available calls. |
| `run.start` | — | `instance`, `extension`, `parameters`, `input`, `input_file`, `materials`, `skill`, `connection`, `caller_skill` | Start a run in an instance or directly from an installed package. |
| `run.list` | — | `instance` | List runs, optionally filtered by instance. |
| `run.get` | `run` | — | Read the run record with its saved settings and history. |
| `run.context` | `run` | — | Prepare readable worker context with the assignment, instructions, contract, project text, and available next operations. |
| `run.call` | `run`, `revision` | `connection`, `input`, `input_file`, `materials`, `skill`, `wait` | Create a child run through a permitted call. `wait: true` puts the parent into the waiting state. `wait: false` keeps it active. |
| `run.advance` | `run`, `revision`, `action` | `result`, `result_file`, `materials` | Apply the transition for an action in a YAML state-machine workflow. For catalogs, use `run.finish` to finish the run. |
| `run.checkpoint` | `run`, `revision`, `note` | `skill` | Save a checkpoint for resuming the run. Catalog runs keep their original skill. |
| `run.finish` | `run`, `revision` | `result`, `result_file`, `materials` | Finish an active run after its child runs have completed. |
| `run.pause` | `run`, `revision`, `question` | — | Record a question and pause the CLI run until an answer arrives. |
| `run.resume` | `run`, `revision`, `answer` | — | Record the answer and continue the paused CLI run. |
| `run.cancel` | `run`, `revision`, `reason` | — | Cancel a run and record the reason. |
| `material.add` | `path` | `instance`, `run` | Add a Markdown revision to the selected owner's store. |
| `material.place` | `instance`, `path`, `to` | `role`, `type`, `metadata` | Publish Markdown in the instance directory and update the map. |
| `material.get` | `id`, `revision` | `instance` | Read an exact revision. |
| `material.describe` | `type` | `instance`, `extension`, `run`, `relations` | Get a type's description and fields in a single provider's scope. `relations: true` includes relation descriptions. |
| `material.list` | — | `instance`, `run` | List current revisions, optionally filtered by owner. |
| `graph` | `id`, `revision` | `instance`, `direction`, `relation` | Get the links for an exact revision. Directions are `outgoing` (default), `incoming`, and `both`. |
| `workspace.sync` | — | — | Rebuild managed views from the store. |

`run.start` accepts exactly one of `instance` and `extension`. `skill.context` selects exactly one of `run`, `instance`, and `extension`. The `connection` field requires `instance` when starting a run or getting skill context. For catalogs, `caller_skill` specifies the skill that declares the alias. Set instance parameters in the instance configuration.

The skill contract determines whether to supply `--input` or `--result`. These shortcuts pass strings. For structured data, use a YAML file or call the operation directly.

The `input` and `result` fields in direct operation calls accept YAML values. For catalogs, FlowKit reads `.md` and `.markdown` files as text and other files as YAML. Paths in `input_file` and `result_file` are relative to the shell's current directory. Pass `materials` as a list of references of the form `{id: ..., revision: N}` to already published revisions. The CLI command `resume RUN` calls `run.context` and reads the run. `run.pause` and `run.resume` save the question and answer on that run record.
