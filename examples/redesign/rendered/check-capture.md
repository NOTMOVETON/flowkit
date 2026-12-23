# check

Check one subquestion against the assigned records.

## inputs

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

## instructions

Is the timestamp absent in any supplied sample? Use only `[startup@2, capture@1, replay@3, test@5, checklist@2]`.

Check the records directly. If evidence is missing, tell the investigator which record you need.

## outputs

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
