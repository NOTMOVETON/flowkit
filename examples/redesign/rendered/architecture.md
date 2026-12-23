Use the agreed project boundaries and report what you verified.

Can we calculate delay for every frame? Use the existing D7 capture. No changes to the sender.

Compare the options and identify the assumptions that could change the choice. Describe your recommendation in `design`, cite its supporting records in the `evidence` list and explain in `limits` where the recommendation stops applying.

Distinguish the proposed design from observed behavior.

If a missing fact could change the design, use `research` to check it. Delegate the investigation to a subagent using the settings chosen by the user.

Base the question on the decision at hand. The investigator can help narrow the scope.

The `question` field holds the question in plain text. The `scope` field sets the search boundaries as text, a reference such as `{path: notes.md}` or an attached copy such as `{file: notes.md}`.

The scope identifies the version, allowed sources and exclusions. Optional `workers.model` and `workers.effort` apply only to helpers and must be specified together.

The investigation returns a text answer in `finding` that distinguishes the specification's guarantees from observations in a sample.

The `sources` list must contain at least 10 distinct supporting records. Two links to one record count once. When evidence falls short, the investigation stays open.

The text in `limits` explains which cases remain unverified and how that affects the decision.

Record the DDS version next to each observation.
