# investigate

Investigate an open question against available evidence.

## inputs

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

## instructions

Use the request and available context to establish what needs checking. Ask only for details you cannot recover from the supplied material.

Is the sender timestamp always present? The supplied scope is `{file: inputs/d7.md}`.

Check that the material is readable and covers the requested version. If it does not, identify the mismatch and ask for the smallest correction that lets you continue.

Identify the claims that need evidence. Compare the records and resolve conflicting observations where possible. If you lack evidence, explain what is missing before returning a result.

If independent checks would help, delegate each one through `check` using the user's settings. Review the evidence yourself before combining the results.

## use.check

Check one subquestion against the assigned records.

### inputs

```yaml
type: object
additionalProperties: false
required: [question, sources]
properties:
  question: {type: string, pattern: '\S', description: Specific subquestion for this helper.}
  sources:
    type: array
    description: References to the records supplied with this subquestion.
    items: {type: string, pattern: '\S'}
    minItems: 1
    uniqueItems: true
```

### outputs

```yaml
type: object
additionalProperties: false
required: [observation, sources, limits]
properties:
  observation: {type: string, pattern: '\S', description: What the assigned records establish.}
  sources:
    type: array
    description: Exact references supporting this observation.
    items: {type: string, pattern: '\S'}
    minItems: 1
    uniqueItems: true
  limits: {type: string, pattern: '\S', description: What remains unknown in this subset.}
```

## outputs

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
