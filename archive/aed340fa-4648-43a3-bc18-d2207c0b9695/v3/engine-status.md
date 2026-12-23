---
id: aed340fa-4648-43a3-bc18-d2207c0b9695
type: core.note@0.3.9
version: 3
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: f9841e0f-836d-4c14-b75c-d31ad82b986a
    version: 8
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: e233b9d3-48b4-4d3b-a7a2-3d374da4614a
    version: 1
- relation: core.based_on@0.3.0
  target:
    id: aed340fa-4648-43a3-bc18-d2207c0b9695
    kind: note
    version: 1
- relation: core.based_on@0.3.0
  target:
    id: aed340fa-4648-43a3-bc18-d2207c0b9695
    kind: note
    version: 2
---
# What has been verified for the engine and Codex adapter?

The 2026-12-23 checks cover the [project engine](../../../knowledge/packages/engine/index.md), the local Codex plugin, the Core starter and independently installed examples. The [acceptance scenarios](../../../knowledge/packages/engine/scenarios.md) connect each behavior to one of eight static case sets. The specification was published first in `eaec05b` and extended for [selective working state](../../../../examples/engine/state-cases.yaml) in `8c9f49d`.

## Reproduce the checks

Use a clean checkout with `uv`, the locked dependencies and Codex CLI 0.179.0 available. The host test creates a temporary profile and uses a loopback server with scripted model responses. It exercises the real Codex client, plugin loader, hooks and MCP transport. It does not evaluate how well a live model follows a workflow.

```bash
FLOWKIT_CODEX_E2E=1 uv run --locked --python 3.11 pytest -q
FLOWKIT_CODEX_E2E=1 uv run --locked --python 3.10 pytest -q tests/engine
FLOWKIT_CODEX_E2E=1 uv run --locked --python 3.12 pytest -q tests/engine
uv build
```

| Check | Result |
|---|---|
| Clean tree, Python 3.11.15 | 693 passed, including 465 engine and adapter tests and 228 existing CLI tests. |
| Engine and adapter, Python 3.10.12 and 3.12.13 | The same 465 checks passed on each interpreter. |
| Source distribution and wheel | Both built. A fresh environment loaded the engine, bundled Core and plugin resources from the installed wheel outside the checkout. |
| Independent packages | 22 additional tests passed against that wheel in six separate example checkouts. These tests require the companion repositories. |
| Installation in a disposable profile | Initial setup, refresh, entry, deactivation and removal succeeded with spaces in the installation path. Removing the plugin preserved the project. |
| Published materials | Checked local links, exact archive editions, content digests, relation targets, examples and the source version for revised notes. |

## Behavior exercised

- [Package lifecycle](../../../knowledge/packages/engine/packages.md) and [context assembly](../../../knowledge/packages/engine/context.md) covered independent versions, invalid projects, explicit links, local instruction changes, raw contracts, selective state, repeated opens and recovery after a failed delivery.
- The [public API](../../../knowledge/packages/engine/api.md) and [assignments](../../../knowledge/packages/engine/sessions.md) covered contract failures, corrections, attachments, restarts, assignment ownership and separate caller and worker contexts.
- In the [Codex adapter](../../../knowledge/packages/engine/adapter.md), a parent, child and grandchild used distinct thread identities. Workers opened and completed assigned work. A separate resume restored entry context. An inactive nested project received no parent entry. Clear and compact events were tested using hook payloads.
- [Extension operations](../../../knowledge/packages/engine/operations.md) covered concurrent updates, stale revisions and replay. In the isolated client an unapproved handler was rejected even when the host allowed the tool. Approving the reviewed release enabled one write. Repeating the request returned the same revision.
- [Knowledge storage](../../../knowledge/packages/engine/knowledge.md) covered exact editions, scoped text matches, supplied semantic references and bounded graph traversal. Embedding generation remains external.
- The [user guide](../../../knowledge/packages/engine/using.md) and [author guide](../../../knowledge/packages/engine/authoring.md) have executable examples. Existing workspace upgrades retain pinned templates and their providers after `3fbbadc`.

## Scope of this release

Existing registered projects remain on their selected versions. The engine does not migrate them. The plugin needs approval in each project. Executable packages require a separate trust decision and run with local user privileges. Domain methods are examples for discussion. The checks establish the mechanics of combining them, without prescribing a workflow for every project.
