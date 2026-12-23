# architecture

Choose a design for a specific scenario.

## inputs

```yaml
type: object
additionalProperties: false
required: [question, constraints]
properties:
  question: {type: string, pattern: '\S', description: 'Which design choice will change the outcome?'}
  constraints: {type: string, pattern: '\S', description: 'What limits the choice and what evidence is available?'}
```

## instructions

Use the agreed project boundaries and report what you verified.

Can we calculate delay for every frame? Use the existing D7 capture. No changes to the sender.

Compare the options and identify the assumptions that could change the choice. Describe your recommendation in `design`, cite its supporting records in the `evidence` list and explain in `limits` where the recommendation stops applying.

Distinguish the proposed design from observed behavior.

## use.research

Investigate an open question against available evidence.

### inputs

```yaml
type: object
additionalProperties: false
required: [question, scope]
properties:
  question:
    type: string
    pattern: '\S'
    description: One uncertainty that could change the decision.
  scope:
    description: Allowed versions, sources and exclusions. Supply text, a live path or an attached file.
    oneOf:
      - {type: string, pattern: '\S'}
      - type: object
        additionalProperties: false
        required: [path]
        properties:
          path: {type: string, pattern: '\S', description: Reference relative to the caller's root.}
      - type: object
        additionalProperties: false
        required: [file]
        properties:
          file: {type: string, pattern: '\S', description: Attach a copy of this file to the assignment.}
  workers:
    type: object
    description: Settings for helpers that the investigator may launch.
    additionalProperties: false
    required: [model, effort]
    properties:
      model: {type: string, pattern: '\S', description: Model for each helper.}
      effort: {enum: [low, medium, high], description: Reasoning effort for each helper.}
```

The `question` field holds the question in plain text. The `scope` field sets the search boundaries as text, a reference such as `{path: notes.md}` or an attached copy such as `{file: notes.md}`.

The scope identifies the version, allowed sources and exclusions. Optional `workers.model` and `workers.effort` apply only to helpers and must be specified together.

### outputs

```yaml
# This example contract asks for ten sources. The threshold belongs to this skill.
type: object
additionalProperties: false
required: [finding, sources, limits]
properties:
  finding: {type: string, pattern: '\S', description: A supported answer to the assigned question.}
  sources:
    type: array
    description: Distinct source references that support the finding.
    minItems: 10
    uniqueItems: true
    items: {type: string, pattern: '\S'}
  limits: {type: string, pattern: '\S', description: What remains unknown and why.}
```

The investigation returns a text answer in `finding` that distinguishes the specification's guarantees from observations in a sample.

Count two links to the same record as one source. Keep the investigation open until `sources` meets the minimum in the output schema.

The text in `limits` explains which cases remain unverified and how that affects the decision.

### use.research.assemble

If a missing fact could change the design, use `research` to check it. Delegate the investigation to a subagent using the settings chosen by the user.

Base the question on the decision at hand. The investigator can help narrow the scope.

## evidence

Record the DDS version next to each observation.

## outputs

```yaml
type: object
additionalProperties: false
required: [design, evidence, limits]
properties:
  design: {type: string, pattern: '\S', description: 'Recommended design, responsibilities and guarantees.'}
  evidence: {type: array, items: {type: string, pattern: '\S'}, minItems: 1, uniqueItems: true, description: 'Sources and observations supporting the choice.'}
  limits: {type: string, pattern: '\S', description: 'Cases that the design cannot cover.'}
```
