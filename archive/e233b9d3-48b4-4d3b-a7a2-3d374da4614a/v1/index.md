---
id: e233b9d3-48b4-4d3b-a7a2-3d374da4614a
type: core.note@0.3.9
version: 1
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: b594c9fd-02ac-577d-beae-1cd938a066a2
    version: 13
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 0dafe11c-7b5e-45ab-8b77-4632de962fb2
    version: 27
---
# What does the FlowKit engine provide?

An agent can work from one project root and call a versioned method in another part of that project. An author maintains the method once. The project selects which instances use it and which local instructions apply. The engine resolves the route, delivers context and checks the data the agents exchange.

## Choose a starting point

- [Use the engine](using.md) to work from a project root, save an observation and cite an exact edition. [Try the example workspace](context.md#compare-two-calls) to compare a caller and a delegated investigator.
- [Write an extension](authoring.md) and try it under two instance names. [Install releases](packages.md) independently and [register a local operation](operations.md) when deterministic code is useful.
- [Set up Codex](adapter.md) to open approved projects through the local MCP server. Other agent environments can call the same [engine interface](api.md).
- [Review the architecture](architecture.md), the [acceptance scenarios](scenarios.md) and the [implementation and verification record](../../../work/proposals/redesign/engine-status.md).

## Keep ownership explicit

| Owner | Responsibility |
|---|---|
| Engine | Project selection, package validation, context composition, delivery history, assignments, revision checks and [knowledge storage](knowledge.md). |
| Core | Short orientation, the six base relations and English guides to using FlowKit and creating packages. |
| Extension | One main process, independent skills, data contracts, optional code and domain state. The extension determines how to interpret a roadmap, review a design or run a study session. |
| Project | Installed versions, instance addresses, declared links, local adjustments and separate work records. |
| Host | Agent identity, model selection, conversation history, permissions, launching workers and returning messages. [Assignment registration](sessions.md) preserves relationships between their results. |

## Compatibility

This specification applies to projects with `flowkit.yaml`. It leaves registered `instance.yaml` projects and their exact archived versions in the [existing CLI](../../../../README.md). The new commands use `.flowkit/engine`. They do not migrate or overwrite `.flowkit/v2`. Use a disposable copy to try a new method. A production migration requires a separate plan.

The public distribution carries a minimal Core snapshot. Independent authoring packages and project data can stay in private repositories. A working example demonstrates a contract without prescribing a domain process. Full CodeProcess, Wiki, Research, Prototyping and Learning methodologies remain separate design work.
