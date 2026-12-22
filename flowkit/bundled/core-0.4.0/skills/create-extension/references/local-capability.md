# Connect an external skill in one place

The development project already has `discuss.architecture`. A registered lab instance, `lab`, provides the `prototype` skill. Only the architect in this discussion should choose to run a trial, and only if the decision cannot be made without measurements. If the owner has authorized changes to the calling project, add these fragments to its `instance.yaml`. Preserve existing connections and `occurrences` entries; do not add duplicate YAML keys. Do not move the binding into package manifests or project templates. For verification, use a separate workspace and a copy of the project outside the packages.

```yaml
connections: {experiments: lab}
occurrences:
  discuss.architecture:
    instructions:
      assembly: [when, consent]
      when: {text: 'Propose a trial only if the decision depends on measurable behavior.'}
      consent: {text: 'Agree with the owner on what question the trial should answer before running it.'}
    use:
      prototype:
        target: connection:experiments/prototype
        shared: {text: 'Use only synthetic text. Do not open any books belonging to the reader.'}
        views:
          brief: {text: 'Provide the hypothesis, trial boundaries, inputs, starting snapshot, and criterion. Return observations, not a release decision.'}
```

`instructions` adds to the architect's method in `discuss.architecture`, not to every worker's instructions. `shared` applies to the new call and its descendants. To add a local rule, give it a name and put it in the right place in `assembly`. For longer text, use a file reference such as `file: 'instance:/rules/trial.md'`. Here, `brief` defines what to pass in and what to get back. Leave the detailed experimental procedure to the provider's skill.

Use an unused alias in `connections`. The `occurrences` entry sets the scope, but reassigning an alias already in use may change targets in other branches. If the trial is genuinely optional, `optional: true` hides the call when its first connection has no binding. It does not hide a target error on a configured connection. If a required trial is unavailable, state what is blocking it instead of substituting another skill.

For an existing instance, get the previous configuration digest from `flowkit instances` and pass it to `flowkit register DIR --expected-config DIGEST`. If the configuration has changed, compare the edits first rather than overwriting them. Before changing the active registration, verify the scope in a separate copy:

1. `flowkit skill children PROJECT discuss.architecture` shows `prototype`. Check `discuss`, standalone `architecture`, and the same path in another instance: none should show `prototype` as an immediate child.
2. `flowkit skill instructions PROJECT discuss.architecture` shows both local parts in the specified order. `flowkit skill brief PROJECT discuss.architecture.prototype` shows the local contract. `flowkit skill view PROJECT discuss.architecture.prototype contract` shows the detailed view if the provider declared it.
3. Give the worker a saved assignment in a new session. Check that the worker received the synthetic-data restriction but not the architect's procedure for getting agreement. Limiting an instruction's scope does not replace limiting permissions in the execution environment.
