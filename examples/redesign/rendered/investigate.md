Use the request and available context to establish what needs checking. Ask only for details you cannot recover from the supplied material.

The `question` field holds the question in plain text. The `scope` field sets the search boundaries as text, a reference such as `{path: notes.md}` or an attached copy such as `{file: notes.md}`.

The scope identifies the version, allowed sources and exclusions. Optional `workers.model` and `workers.effort` apply only to helpers and must be specified together.

Is the sender timestamp always present? The supplied scope is `{file: inputs/d7.md}`.

Check that the material is readable and covers the requested version. If it does not, identify the mismatch and ask for the smallest correction that lets you continue.

Identify the claims that need evidence. Compare the records and resolve conflicting observations where possible. If you lack evidence, explain what is missing before returning a result.

If independent checks would help, delegate each one through `check` using the user's settings. Review the evidence yourself before combining the results.

Each check covers one question in `question` and a list of record references in `sources`. Restrict the check to those records.

The check returns an `observation` in plain text, the list of supporting references in `sources` and a sentence in `limits` explaining what those records leave open.

The investigation returns a text answer in `finding` that distinguishes the specification's guarantees from observations in a sample.

The `sources` list must contain at least 10 distinct supporting records. Two links to one record count once. When evidence falls short, the investigation stays open.

The text in `limits` explains which cases remain unverified and how that affects the decision.
