---
id: aed340fa-4648-43a3-bc18-d2207c0b9695
type: core.note@0.3.9
version: 2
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
---
# What has been verified for the engine and Codex adapter?

This record tracks the [engine specification](../../../knowledge/packages/engine/index.md). The target is a working local engine, an installable Codex adapter, a small Core and independent extension examples. Domain workflows remain drafts for review. Existing 0.9 projects remain on their registered versions.

## Specification checkpoint

The [scenarios](../../../knowledge/packages/engine/scenarios.md) connect each behavior to a static input. The [API](../../../knowledge/packages/engine/api.md), [package lifecycle](../../../knowledge/packages/engine/packages.md), [context rules](../../../knowledge/packages/engine/context.md), [sessions](../../../knowledge/packages/engine/sessions.md), [operations](../../../knowledge/packages/engine/operations.md) and [knowledge storage](../../../knowledge/packages/engine/knowledge.md) define the client boundary. Installation and host behavior have a separate [adapter contract](../../../knowledge/packages/engine/adapter.md).

At the documentation checkpoint the staged workspace and examples are specification inputs. Production implementation and integrated runtime checks follow the documentation checkpoint. A host probe or a parsed manifest alone does not establish a successful release.

## Delivery checks

- Exercise the [state projection](../../../../examples/engine/state-cases.yaml) with two independent instances, changed revisions and previews. This check is pending at the specification checkpoint.
- Install into a clean environment and exercise the [user](../../../knowledge/packages/engine/using.md) and [author](../../../knowledge/packages/engine/authoring.md) guides.
- Exercise all registered tools, including negative contracts, untrusted handlers, independent instances, concurrent writes, restart and delivery recovery.
- Verify a staged Codex plugin with disposable settings, an active project, a second inactive directory and a child thread. Preserve the user's actual profile.
- Check installed wheel resources, legacy regression tests, exact published note relationships and upstream commit identities.
