# `prototype` contract for coordinators

Assign an experiment when reading the authorized source is not enough and a single isolated experiment can distinguish outcomes that matter to the decision. Decide in advance what would disprove the hypothesis and when the experiment would be inconclusive. Get approval if the chosen route requires it. Do not substitute a live system, real data, or network access for the supplied snapshot. Rules for a specific skill path may narrow the scope, for example by allowing only synthetic text.

## What to provide

Specify the full skill path: `prototype` when invoked directly, `investigate.prototype` for a step in a local investigation, or the path with the alias shown in the requesting project. For a nested step, check the path with `flowkit skill children PROJECT PATH`. Supply all five fields in the step's own `assignment.inputs`, even if the parent already has some of the data:

```yaml
hypothesis: {text: 'In this model, query case does not affect the ID returned.'}
scope: {text: 'An isolated local model using the supplied dataset, with no network access or live library application.'}
inputs: {data: [ORWELL, Orwell]}
snapshot: {text: 'Orwell → book-1; Wells → book-2.'}
criterion: {text: 'Each query returns exactly the list [book-1].'}
```

The `hypothesis` must be falsifiable. The `scope` specifies the authorized environment, data, and changes. In `inputs`, give the literal values, including order and whitespace when they matter. In `snapshot`, specify a fixed starting state or an exact authorized version of the dataset. In `criterion`, name the value to check: two empty lists would match each other but would not meet this criterion. In `result`, ask for a reproducible observation. In `return`, name the immediate coordinator and specify any requirement to save the observation separately.

## What to accept in the response

Expect an outcome for each input, a verdict against the criterion, the environment, the snapshot, the shortest way to reproduce the experiment, and the limits of the conclusion. Example observation: “In a local Python 3 model with the two supplied records, comparing with `name.casefold() == query.casefold()` gave `ORWELL → [book-1]` and `Orwell → [book-1]`. The criterion was met. Use `origin: model`. The application and other datasets were not checked.” If the model implements one of two conflicting interpretations of the manual, the result shows what follows from that interpretation, not which interpretation the application uses. An observation does not replace a report, a product recommendation, or authorization to implement a change. If the assignment includes saving the observation, require a confirmed address for `research.observation@0.7.3`; otherwise, accept the findings without a saved material.

**Example blocker:** “The `snapshot` points to a catalog, but no version or access permission was provided. The experiment was not run. Provide an authorized copy or agree on a new input.” A blocker does not disprove the hypothesis. Different lists from an experiment that did run are a valid observation.
