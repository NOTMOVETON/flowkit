# Add one local capability

Suppose a development project already has `discuss.architecture`. A registered laboratory called `lab` offers `prototype`. Only the architect inside this discussion should choose that experiment. When authorized to configure **the caller**, merge these sections into that customer's `instance.yaml` (keep existing aliases and other settings). Keep this binding out of both packages and their project templates. Set up any runnable example in a separate workspace outside the packages:

```yaml
connections: {experiments: lab}
occurrences:
  discuss.architecture:
    instructions:
      assembly: [when, consent]
      when: {text: 'Consider a prototype only if the choice depends on observed performance.'}
      consent: {text: 'Agree on the question with the owner before launching the experiment.'}
    use:
      prototype:
        target: connection:experiments/prototype
        shared: {text: 'Use only synthetic text. Do not read the library.'}
        views:
          brief: {text: 'Give a hypothesis, scope, inputs, snapshot and criterion. Expect observations, not a release decision.'}
```

`instructions` completes this architect's full method. It does not go to every worker. `shared` goes with the new use and its descendants. Add a named section and include it in `assembly` at the intended position. For a longer local rule use `file: 'instance:/rules/trial.md'`. Use an unclaimed alias. `optional: true` on a use hides a missing first connection, not a broken target. Never grant a project-wide connection under an alias already used elsewhere if you intend to limit the new capability to one branch.

Register the edited manifest with `register DIR --expected-config DIGEST`, using the prior public configuration digest. Verify with a disposable copy before changing a live registration:

1. `skill children PROJECT discuss.architecture` includes `prototype`. Compare `discuss`, standalone `architecture` and the same project in another instance. None should acquire this child directly.
2. `skill instructions PROJECT discuss.architecture` shows both local rules in order. `skill brief PROJECT discuss.architecture.prototype` shows the local contract summary. `skill view PROJECT discuss.architecture.prototype contract` reads the provider's more detailed view if declared.
3. Deliver an actual saved assignment to a clean worker. Check that the synthetic-data restriction appears but the coordinator's method does not. A scoped instruction is not an operating-system permission boundary.
