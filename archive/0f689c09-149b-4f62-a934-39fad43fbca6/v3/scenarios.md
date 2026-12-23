---
id: 0f689c09-149b-4f62-a934-39fad43fbca6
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
    id: 0f689c09-149b-4f62-a934-39fad43fbca6
    kind: note
    version: 1
- relation: core.based_on@0.3.0
  target:
    id: 0f689c09-149b-4f62-a934-39fad43fbca6
    kind: note
    version: 2
---
# Which scenarios establish that the engine is ready for an extension?

Start from an empty temporary project and the [workspace example](../../../../examples/engine/workspace/flowkit.yaml). Every run uses a private home and configuration directory. The scenarios below define observable behavior. The [verification record](../../../work/proposals/redesign/engine-status.md) separates planned checks from results.

| Scenario | Expected observation | Static input |
|---|---|---|
| Start in a standalone project and in a nested wiki directory | The nearest manifest selects the root. A root entry lists available destinations. A direct path loads the selected context. An unrelated directory stays quiet. | [Engine requests](../../../../examples/engine/api-cases.yaml) |
| Use two instances of one release | Only the lab's discussion route offers the local research contract. A new release leaves its sibling on the earlier release. A stale selection fails. | [Packages](../../../../examples/engine/packages-cases.yaml) |
| Preview a method and then execute it | The preview exposes its public contract. Execution adds the selected method. A large instruction is either complete or produces a size error. A new session receives its own context. | [Context](../../../../examples/engine/context-cases.yaml) |
| Interrupt a nested investigation | The two replies can finish in either order. The coordinator finds the finished result and the exact missing assignment. A different investigation in the same session stays separate. | [Sessions](../../../../examples/engine/sessions-cases.yaml) |
| Correct a bad input or result | Invalid shapes commit no change. A meaningful objection requests correction on the same assignment. The new result must still satisfy the output schema. | [Assignment transitions](sessions.md#request-a-correction) |
| Save progress through executable code | Untrusted code never runs. The named operation confirms an atomic state change. A repeated request recovers the receipt. Concurrent changes at one base cannot both win. | [Operations](../../../../examples/engine/operations-cases.yaml) |
| Resume from a saved summary | Only named properties appear. A later change refreshes the relevant implicit context. A preview never discloses the stored values. | [State](../../../../examples/engine/state-cases.yaml) |
| Research existing notes | Read a pinned older edition, follow graph links and combine with supplied semantic hits. Exclude disabled and similarly named neighboring scopes. | [Knowledge](../../../../examples/engine/knowledge-cases.yaml) |
| Install and remove the Codex plugin | Discover the staged plugin, enable it in an isolated profile, deliver the approved project's entry, exercise an MCP tool, distinguish a child, revoke access and preserve project files on removal. | [Adapter](../../../../examples/engine/adapter-cases.yaml) |

## Run the author's loop

Follow [the reading example](authoring.md) using the supplied claim. Try a contradictory claim and review the reasoning. Check that the local quotation requirement affects one instance. A second author should be able to repeat the example using only the published instructions and the project checkout.

## Test failures before release

Check duplicate keys, unknown fields, invalid references, recursive assembly, traversal through links, swapped package content, lost acknowledgments, replays with different inputs, malformed handler output and stale state. Verify failures against the stored result as well as the response. A user should be able to recover from each ordinary failure without editing the internal registry or session store.

## Reproduce the checks

From a checkout, use the locked environment. The native host case requires the Codex CLI. It uses a temporary profile, a loopback model fixture and synthetic project data. Without the environment flag the normal suite skips that one host case.

```bash
uv run --locked pytest -q tests/engine
FLOWKIT_CODEX_E2E=1 uv run --locked pytest -q
uv build
```

[Engine tests](../../../../tests/engine/) exercise the [documented terminal examples](../../../../tests/engine/test_engine_guides.py), [API requests](../../../../tests/engine/test_api.py), [real Codex installation](../../../../tests/engine/test_codex_host.py) and the component contracts. The complete run includes the registered workspace regression suite.
