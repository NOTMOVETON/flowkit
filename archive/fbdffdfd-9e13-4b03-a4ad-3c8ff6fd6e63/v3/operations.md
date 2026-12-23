---
id: fbdffdfd-9e13-4b03-a4ad-3c8ff6fd6e63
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
    id: fbdffdfd-9e13-4b03-a4ad-3c8ff6fd6e63
    kind: note
    version: 1
- relation: core.based_on@0.3.0
  target:
    id: fbdffdfd-9e13-4b03-a4ad-3c8ff6fd6e63
    kind: note
    version: 2
---
# How does an extension run code and confirm a state change?

The extension declares an operation once in `extension.yaml`. The caller selects an instance and a registered name. A skill may list the operation to show its contract early. The same operation works without an active skill. Looking up an operation or opening a skill runs no handler. See [package installation and trust](packages.md) and [context assembly](context.md).

## Execute a registered operation

1. Read the instance with `state` to obtain its current revision and state. A new instance starts at revision 0 with an empty mapping. Different instances of a package have independent state. An optional package-level `state.schema` validates the initial empty mapping and every snapshot. A package change that cannot read the current snapshot requires an explicit migration.
2. Call `call` with `instance`, `operation`, `inputs`, `expected_revision` and a fresh `request_id`. Keep that ID for retries of the same request. The package supplies the relative Python file in `handler` and the input and output contracts. The caller supplies data only.
3. FlowKit checks the selected release, the user's explicit trust grant for its digest and project, and the inputs. A receipt lookup precedes the revision check. A stale revision yields `stale_revision` with the current revision. Reconcile any conflicting change and use a new request ID.
4. For a fresh request, FlowKit invokes the registered Python file as a separate process without a shell. It verifies the proposal and the complete public reply before committing the state and receipt in one transaction. Validation failures, a nonzero exit, an oversized reply or a timeout produce no successful receipt.

## Write a handler

Read one JSON object from standard input with `inputs`, `state` and `revision`. Write one JSON object to standard output. Put the operation's public fields in `result`. An optional `state` mapping replaces the entire instance snapshot. Keep unrelated keys when updating a record. Omitting `state` leaves the snapshot unchanged. Map keys must be strings. Logs on standard output, duplicate keys, non-finite numbers and extra protocol fields are invalid.

```json
{"inputs":{"done":"Verified the parser"},"state":{"done":"Added the parser"},"revision":7}
```

```json
{"result":{"done":"Verified the parser"},"state":{"done":"Verified the parser"}}
```

The Python process runs with the local user's operating-system permissions. Trust only reviewed code. A separate process provides no sandbox. Design handlers as deterministic state proposals. A transaction covers FlowKit data only. Remote writes, publication and other external effects require their own recovery protocol.

The engine starts an isolated Python interpreter with an empty environment and the approved package as its working directory. Imports search Python's libraries before the handler's directory and package root. Bytecode generation is disabled. The handler must finish within ten seconds and each output stream is limited to one MiB. Keep supporting modules in the reviewed package. See the [complete operation walkthrough](../../../../examples/engine/README.md#save-progress-with-one-python-operation) for the manifest, handler, approval and retry commands.

## Use the receipt

The extension's output schema covers the full reply. FlowKit inserts the reserved fields `ok`, `revision` and `mutation`. A successful call yields the operation's data and one of three statuses.

| Status | Meaning |
|---|---|
| `saved` | FlowKit committed a changed snapshot and incremented its revision once. |
| `unchanged` | The state stayed equal. The request has a durable receipt at the same revision. |
| `replayed` | An exact retry returned the original result and revision with `mutation.original_call`. The handler did not run again. |

After success, continue from the receipt. Reopening files to confirm that same save is unnecessary. A lost response can be recovered with the same request ID, operation, instance, inputs and expected revision. A different effect under that ID yields `request_id_conflict`. An old receipt describes its own commit even after newer writes. Request current state separately when that matters.

The project-local SQLite store keeps YAML snapshots and receipts together. Concurrent changes serialize at commit. A retry of the same request cannot commit a second change. [Static operation cases](../../../../examples/engine/operations-cases.yaml) cover independent instances, lost replies and rejected proposals.

To include the result in a future method, declare the useful top-level fields in the extension's state schema. Select these with a [state assembly](context.md#include-a-small-part-of-working-state). A progress summary, discussion queue and roadmap each belong to the extension that understands them.
