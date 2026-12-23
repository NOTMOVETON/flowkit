---
id: 8e9e1ca8-2a0f-4b40-9810-83ecb1144781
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
    id: 8e9e1ca8-2a0f-4b40-9810-83ecb1144781
    kind: note
    version: 1
---
# How does a client make an engine request?

Use `flowkit-engine` for a project containing `flowkit.yaml`. From a development checkout run `uv run --locked flowkit-engine`. Use an explicit `--root DIRECTORY` or start inside a project. Discovery stops at the nearest project marker. Invalid or inactive inner projects must not fall through to a parent. Administrative commands are local. The [Codex plugin](adapter.md) exposes agent operations only.

## Administer a project

| Command after `flowkit-engine --root DIRECTORY` | Effect |
|---|---|
| `init [--core-source SOURCE]` | Create a standalone project with one Core instance. Select the bundled starter or a reviewed Core source directory with an entry skill. Leave an existing manifest intact. |
| `validate [SOURCE]` | Validate a local package directory or the entire selected project with all bindings. |
| `install SOURCE` or `install --bundled core@1.0.0` | Check and install an immutable snapshot. The receipt includes its exact reference and digest. |
| `list` | Inspect installed releases and their digests. |
| `select INSTANCE REF --expected OLD_REF` | Switch one selection after validating the new project. Use the same command with the references exchanged to restore the previous release. |
| `trust REF --digest DIGEST` or `revoke REF` | Grant or revoke local handler execution after the owner reviews the exact package. |
| `allow-path DIRECTORY` or `revoke-path DIRECTORY` | Manage access to a separately located project description or repository instructions. |
| `tools` | Inspect the agent operations and their argument schemas. |

Several packages may need to be installed before a copied project can validate. Use a dedicated source directory for each release. [Package lifecycle](packages.md) defines validation, collisions and version selection.

## Call an agent operation

Use `--session KEY` before the agent command or set `FLOWKIT_SESSION`. Reuse that key for the same retained history. Each child has its own identity. Add `--json` before the command to obtain a machine-readable result. The CLI accepts `open [ADDRESS]` with `--full`, `--mode delegated`, `--limit-bytes N` and either `--inputs JSON` or `--inputs-file PATH`. Use `open --assignment-id ID` to recover an assignment. Use `brief ADDRESS` to inspect a contract. Use `request NAME --args JSON` or `request NAME --args-file PATH` for a named operation and structured arguments. A single argument file contains one YAML or JSON mapping.

| Operation | Inputs and result |
|---|---|
| `open` | Optional `address`, `inputs`, `mode`, `full` and `limit_bytes`. Use `assignment_id` instead of a target and inputs to open the registered assignment as its executor. Returns [instructions](context.md). |
| `brief` | Resolve an exact skill or registered operation address and return its public contract. |
| `reset` | Forget earlier delivery acknowledgments for this session. |
| `assignments.create`, `get`, `resume`, `problem`, `correct`, `complete`, `attachment` | Use the `assignments.` prefix for each [assignment action](sessions.md). |
| `state`, `call` | Inspect an instance or [invoke a trusted operation](operations.md) by name and receive a revisioned receipt. |
| `notes.read`, `notes.save`, `search` | Read and publish [exact editions](knowledge.md) and follow evidence in a selected scope. |

The Python boundary is `flowkit.engine.api.dispatch(root, session_id, operation, arguments)`. Arguments are a mapping. `TOOLS` lists descriptions and closed input schemas. Unknown fields fail before dispatch. `ok: true` accompanies the requested text or structured result. Failures carry `ok: false` and an `error` with `code`, `message` and relevant details. A CLI failure exits nonzero. An error is never a successful mutation receipt. Leave diagnostics, stack traces and transport tokens out of ordinary context.

An adapter passes an opaque `delivered` value from a successful open to the internal `acknowledge` operation only after writing the complete response. This handshake is private to the adapter. If delivery cannot be confirmed, the engine can send the missing instructions again. [Session recovery](sessions.md) covers resets, retries and required inputs.

The handoff below shows the core of a local client. The caller supplies the canonical project root and its own session identity. A failed write must stop before acknowledgment. A lost acknowledgment can safely cause a repeated instruction.

```python
from flowkit.engine.api import dispatch


def open_method(root, session, address, stream):
    result = dispatch(root, session, "open", {"address": address})
    if not result["ok"]:
        return result
    delivery = result.pop("delivered", None)
    if stream.write(result["text"]) != len(result["text"]):
        raise OSError("Incomplete context delivery")
    stream.flush()
    if delivery:
        receipt = dispatch(root, session, "acknowledge", {"delivered": delivery})
        if not receipt["ok"]:
            return receipt
    return result
```

Only context delivery has this handshake. Keep all fields of an extension's result, even if an operation happens to return a field named `delivered`.

See the [static requests](../../../../examples/engine/api-cases.yaml), [first project](using.md) and [full acceptance scenarios](scenarios.md).
