# Maintain Slate materials

Keep each material focused on one coherent subject. Choose a type by content, and create materials only when their contents are needed.

| Type | What to record and revisit |
| --- | --- |
| `slate.brief` | Objective, audience, context, and scope. If the objective changes, check the specification for consistency. |
| `slate.spec` | Expected observable behavior, conditions, and constraints. Mark what is required and what has been implemented. |
| `slate.plan` | Intended actions, reasons for their order, and conditions for starting. Mark steps that remain pending. |
| `slate.steps` | A reproducible sequence with input and expected outcome. Clarify steps when ambiguities arise. |
| `slate.checks` | A testable claim, a way to verify it, and the actual outcome when verified. Keep planned checks distinct from successful runs. |
| `slate.result` | Actual result, completed checks, and limitations. Report completed work. |
| `slate.note` | An observation or explanation with provenance. Identify illustrative examples and real observations. |
| `slate.question` | The question, purpose, known facts, and gaps. Revisit the question when new evidence arrives and keep it open until resolved. |
| `slate.decision` | The agreed choice, rationale, alternatives, and consequences. Publish a new version if the choice changes. |

`ontology.yaml` declares domain types under `types`. Types describe contents. Use `core.based_on` when a material substantively draws from its source. A navigational link alone requires no graph edge.

Published note frontmatter contains `id`, `version`, and `type`. The filename without its extension supplies the title. For a new Markdown draft, specify the type and let FlowKit assign the ID and version at placement. To publish a substantive revision with `material.place`, use the existing destination with the same `id` and the current version in `based_on`. Omit top-level `version` and `revision` from placement drafts. FlowKit preserves the previous version in the archive. Store graph edges in `relations` as `{relation: core.based_on@0.1.1, target: {kind: note, id: UUID, version: 1}}`. Set `target.version` to the exact version you read. Verify that the target and version exist and avoid self-references and duplicate edges. A path through the graph alone does not establish another direct dependency. Backlinks are computed.

Placement updates the map. Update only the necessary current references. Previously pinned inputs keep their versions until explicitly revisited. Moving a file preserves its ID. These nine types need no extra attributes. Add metadata only when it has a specific purpose.
