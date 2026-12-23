# Reading notes and their relationships

Use `core.note@0.3.9` for an ordinary Markdown note. Answer one question, state the evidence and its limits, and cite the exact editions used. If a nearby note already answers the question, consider updating it.

Each relationship points from the source note to a target. Choose the exact definition whose meaning matches the relationship.

| Relation | Direction and example |
|---|---|
| `core.about@0.3.0` | A material points to its main subject, such as a trial report or a project being reviewed. |
| `core.based_on@0.3.0` | A result points to the exact evidence, decision or earlier content it used. |
| `core.part_of@0.3.0` | A component points to its containing work. |
| `core.requires@0.3.0` | Dependent material points to its prerequisite. |
| `core.refines@0.3.0` | A precise explanation points to the statement it clarifies, preserving its meaning. |
| `core.illustrates@0.3.0` | A concrete example points to the idea or behavior it demonstrates. |

A note target uses `kind: note`, the target's UUID as `id` and its published `version`. An instance target uses `kind: instance` and its full `id`. Links to note editions remain pinned when later editions appear. Read relevant sources before judging a relationship. Keep subject-specific definitions in the extensions that own them.
