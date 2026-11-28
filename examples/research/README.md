# Research

[research@0.4.1](extension/extension.yaml) provides two skills in its [catalog](extension/process.yaml).

- [research](extension/skills/flowkit-research/SKILL.md) takes a question and publication destination, gathers evidence, runs synthesis, and returns an exact reference to the published `research.report`.
- [synthesize](extension/skills/synthesize/SKILL.md) compares supplied materials and returns conclusions, limitations, and gaps. A question is optional. The skill works with existing evidence.

For a question such as “Is a request safe to retry after a timeout?”, choose `research`. To compare existing observations [A](../portal/Research/Request%20creation/Record%20created%20before%20timeout.md) and [B](../portal/Research/Request%20creation/Retry%20with%20a%20new%20identifier.md), choose `synthesize`. The illustrative observations cover only the modeled behavior.

[research-code](../research-code/README.md) defines a full local research catalog with an additional prototyping step. The base Research package uses its own synthesis skill.

Use `skill.context` for a skill in the current run, or `run.call` with a local alias to create a separate child run. `run.checkpoint` records why work stopped and how to proceed. `run.finish` finishes the current run.

The [Portal walkthrough](../README.md#review-and-publish-the-result) shows how to publish a Markdown draft with `flowkit place`, `--type`, and `--metadata`. On first publication, the CLI assigns the ID and version and derives the title from the filename. The [type instructions](extension/notes/report.md) explain how to include exact evidence references and publish a revision.
