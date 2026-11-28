# FlowKit command line

- [Everyday commands](#everyday-commands)
- [Calling an operation](#calling-an-operation)
- [Tracing](#tracing)
- [Operation reference](#operation-reference)

## Everyday commands

`flowkit [--workspace DIR] COMMAND` uses the current directory by default. Put global flags before the command. Paths in CLI arguments are relative to the shell's current directory unless a command specifies a different base.

| Command | What it does |
| --- | --- |
| `flowkit --version` | Print the CLI version. |
| `flowkit --help`, `flowkit COMMAND --help` | Show help. |
| `flowkit init DIR` | Initialize a workspace and install the bundled `core@0.1.1` package. |
| `flowkit guide` | Print the built-in agent guide. |
| `flowkit install PATH [--request-id ID]` | Install a package from a directory containing `extension.yaml`. |
| `flowkit register PATH [--request-id ID]` | Register an instance from the path to `instance.yaml` or its directory. |
| `flowkit context INSTANCE` | Get the capability map, project files, runs, and list of published materials. |
| `flowkit context INSTANCE --skill SKILL` | Get the instructions and contract for a skill in the instance. |
| `flowkit context INSTANCE --for place [--role ROLE] [--type TYPE]` | Get publishing rules, layout, a command template, and optional instructions for a specific material type. |
| `flowkit state INSTANCE [ROLE ...]` | Read project documents by role. The default role is `active`. |
| `flowkit state INSTANCE --save CHANGES.yaml [--request-id ID]` | Save a coordinated set of state and roadmap changes. |
| `flowkit start INSTANCE SKILL [--input TEXT \| --input-file PATH] [--request-id ID]` | Create a run and return its ID and revision. |
| `flowkit delegate RUN ALIAS --revision N [--input TEXT \| --input-file PATH] [--request-id ID]` | Create a child run by alias and return a command for the worker. |
| `flowkit resume RUN` | Read the context needed to resume a run by ID. |
| `flowkit finish RUN --revision N [--result TEXT \| --result-file PATH] [--request-id ID]` | Finish a run with a result using its current revision. |
| `flowkit place INSTANCE SOURCE --to RELPATH [--role ROLE] [--request-id ID]` | Publish Markdown from `SOURCE` to a path relative to the instance directory. Returns an exact reference. |
| `flowkit trace ID [--details]` | Read the local trace tree. `--details` includes arguments and the saved response. |
| `flowkit operations` | List operations and their required and optional fields. |
| `flowkit schema NAME` | Print the `extension`, `instance`, `material`, or `run` schema. |
| `flowkit call OPERATION [--args YAML \| --args @FILE] [--request-id ID]` | Call an operation directly. |

## Calling an operation

The `--args` flag accepts a YAML mapping. For longer requests, use `--args @request.yaml`. A successful response contains `ok: true` and `result`. A failed operation returns `ok: false`, an `error` field, and a nonzero exit code. A call without arguments uses an empty mapping.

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

Tracing is off by default. Put `--trace` before the command. The YAML response includes a `trace_id`. Use `--trace-parent ID` for the next call in the chain. It also enables recording. Use the optional `--actor NAME` to label the worker with a name you choose. When you start a run with tracing enabled, the returned resume command already includes `--trace-parent`.

```bash
flowkit --workspace "$demo" --trace --actor coordinator context retry-demo
flowkit trace '<trace_id>'
flowkit trace '<trace_id>' --details
```

On Linux, FlowKit stores traces in `$XDG_STATE_HOME/flowkit/trace.sqlite3` or in `~/.local/state/flowkit/trace.sqlite3` if `XDG_STATE_HOME` is unset. Traces are local and may include the full context that FlowKit returned, including inputs, results, and instructions.

## Operation reference

The fields below match `flowkit operations`. Individual operations may also require exactly one source, owner, or way to supply input.

| Operation | Required fields | Optional fields | What it does |
| --- | --- | --- | --- |
| `extension.install` | `path` | — | Save a package snapshot under its exact `name@version` ID. |
| `extension.list` | — | — | List installed versions. |
| `extension.describe` | `extension` | `parameters`, `skill` | Get descriptions of all skills or of a selected skill. |
| `instance.register` | `path` | — | Associate an instance ID with its configuration on disk. |
| `instance.context` | `instance` | — | Get configuration, project files, and lists of skills, runs, and materials. |
| `state.read` | `instance` | `roles` | Get documents and their current digests. |
| `state.save` | `instance`, `documents` | — | Save documents after checking the original digests. |
| `roadmap.context` | `instance`, `entry` | `work`, `mode` | Read the current or next plan item. Use `mode: resume` by default and `mode: next` for the next item. |
| `placement.context` | `instance` | `role`, `type` | Get placement context and, if a type is supplied, its description and instructions. |
| `connection.describe` | `connection` | `instance`, `run`, `skill`, `caller_skill` | Get the contract and caller instructions by alias in the scope of an instance or run. |
| `skill.context` | `skill` | `run`, `instance`, `connection`, `extension`, `parameters`, `input`, `input_file`, `materials`, `caller_skill` | Get skill instructions, contract, input, and available calls. |
| `run.start` | — | `instance`, `extension`, `parameters`, `input`, `input_file`, `materials`, `skill`, `connection`, `caller_skill` | Start a run in an instance or directly from an installed package. |
| `run.list` | — | `instance` | List runs, optionally filtered by instance. |
| `run.get` | `run` | — | Read the run record with its saved settings and history. |
| `run.context` | `run` | — | Prepare worker context with state, instructions, and related runs. |
| `run.call` | `run`, `revision` | `connection`, `input`, `input_file`, `materials`, `skill`, `wait` | Create a child run through a permitted call. `wait: true` puts the parent into the waiting state. `wait: false` keeps it active. |
| `run.advance` | `run`, `revision`, `action` | `result`, `result_file`, `materials` | Apply the transition for an action in a YAML state-machine workflow. For catalogs, use `run.finish` to finish the run. |
| `run.checkpoint` | `run`, `revision`, `note` | `skill` | Save a checkpoint for resuming the run. Catalog runs keep their original skill. |
| `run.finish` | `run`, `revision` | `result`, `result_file`, `materials` | Finish an active run after its child runs have completed. |
| `run.pause` | `run`, `revision`, `question` | — | Pause a run to ask for clarification. |
| `run.resume` | `run`, `revision`, `answer` | — | Save the answer and return the run to the active state. |
| `run.cancel` | `run`, `revision`, `reason` | — | Cancel a run and record the reason. |
| `material.add` | `path` | `instance`, `run` | Add a Markdown revision to the selected owner's store. |
| `material.place` | `instance`, `path`, `to` | `role` | Publish Markdown in the instance directory and update the map. |
| `material.get` | `id`, `revision` | — | Read an exact revision. |
| `material.describe` | `type` | `instance`, `extension`, `run`, `relations` | Get a type's description and fields in a single provider's scope. `relations: true` includes relation descriptions. |
| `material.list` | — | `instance`, `run` | List current revisions, optionally filtered by owner. |
| `graph` | `id`, `revision` | `direction`, `relation` | Get the links for an exact revision. Directions are `outgoing` (default), `incoming`, and `both`. |
| `workspace.sync` | — | — | Rebuild managed views from the store. |

`run.start` accepts exactly one of `instance` and `extension`. `skill.context` selects exactly one of `run`, `instance`, and `extension`. The `connection` field requires `instance` when starting a run or getting skill context. For catalogs, `caller_skill` specifies the skill that declares the alias. Set instance parameters in the instance configuration.

The `--input` and `--result` shortcuts pass strings. For structured data, use a YAML file or call the operation directly.

The `input` and `result` fields in direct operation calls accept YAML values. For catalogs, FlowKit reads `.md` and `.markdown` files as text and other files as YAML. Paths in `input_file` and `result_file` are relative to the shell's current directory. Pass `materials` as a list of references of the form `{id: ..., revision: N}` to already published revisions. The CLI command `resume RUN` calls `run.context`. The `run.resume` operation records the answer to a previously asked question.
