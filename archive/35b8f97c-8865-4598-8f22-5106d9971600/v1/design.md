---
type: core.note@0.1.5
id: 35b8f97c-8865-4598-8f22-5106d9971600
version: 1
relations: []
---

# Agreed requirements for future versions

This page retains seven agreed design topics ahead of implementation. The [product map](../process/knowledge/system/concepts/FlowKit.md) places them alongside the scenarios and current implementation boundaries; the [agent response contract](../process/knowledge/system/contracts/Agent%20responses.md) defines ordinary interaction. The [CLI reference](cli.md) covers current commands and formats.

- **Owner archives.** Moving a note should preserve its ID, and publishing a new title should create a new version. The `split`, `merge`, and `replacement` events link exact versions through `from` and `to`. Reviewing notes that use those versions remains a separate action. The interface for recording events is still open.
- **Instance links and schema evolution.** The target `{kind: instance, id: portal}` identifies an instance. To pin the terms of the work, reference the exact version of the note that records them. The graph should show unresolved targets and definitions. Pin versions of third-party types and relations explicitly. Different definition content under the same ID constitutes a conflict.
- **Consistent project completion.** Save confirmed results and exact references before removing active state, including for child work. Update the roadmap when a material is explicitly linked to an item. A single operation should commit material placement, the map, state changes, and roadmaps together.
- **Feedback queue.** An optional `inbox/` can hold feedback whose destination is unclear, and `tmp/` can hold temporary files. Retain unprocessed feedback. The intake interface, handling of processed feedback, and cleanup rules remain open.
- **Operation context.** Placement context should select the map excerpts and document template relevant to the task. Child workers should receive the parent project's rules relevant to their assignment.
- **Working without the engine and moving between workspaces.** Task instructions should support manual execution independently of storage and validation commands. The scope of manual workflows and transfers between workspaces with different materials and packages require separate design.
- **Trace continuity.** When the agent environment supports it, the trace should link the worker to the session and show the exact order of instruction layers after substitution.
