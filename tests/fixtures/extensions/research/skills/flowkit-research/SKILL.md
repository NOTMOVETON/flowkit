---
name: flowkit-research
description: Investigate a defined question in a standalone or delegated FlowKit run and produce a report with findings, evidence, and limitations.
---

# FlowKit research

Use `flowkit operations` to discover operation inputs. Put arguments in a YAML file and call `flowkit --workspace PATH call OP --args @request.yaml`. FlowKit prints the response as YAML.

For a standalone call, use `extension.describe` with the installed extension version and optional `parameters` to get its caller instructions and effective formats. Start a saved run with `run.start` using the same settings. An instance can also start it with its configured parameters. Supply `question` and optional `purpose` through `input` or `input_file` and follow the caller instructions to delegate the run. As the worker, use the handoff command or `run.context` to load the current state, instructions, parameters, and materials. Use a fresh run revision for each mutation and `run.checkpoint` to record findings and gaps across sessions.

Apply the configured `constraints` when present. Inspect pinned materials with `material.get` using the exact `id` and `revision` in each reference. Use any relevant connected collection and permitted sources available to the worker. Cite what you actually consult and state access or evidence limitations. If instructions conflict in a way that prevents progress, surface the conflict before proceeding.

Use the configured `output_template` when present. Register the report with `material.add` using the run ID. The Markdown frontmatter identifies the report and pins the materials it cites.

```yaml
---
type: research.report
title: Evidence for the intake-queue pilot
relations:
  - relation: based_on
    target: source-id
    revision: 1
---
```

Cite host sources in the report body when they have no material reference. Each relation must pin both the target material ID and its exact consulted revision. Omit `relations` if there are no linked materials. FlowKit assigns IDs to new materials and stores every revision as an immutable snapshot. To revise a report, keep its `id` and set `based_on` to the current revision. FlowKit allocates the next revision and earlier snapshots remain readable by their original references.

Use `run.advance` with action `complete` and the effective output schema shown in the worker context. The default result contains `summary` and `limitations` (a list of strings). Use `result` or `result_file` and include the report reference in `materials`, such as `{id: report-id, revision: 1}`. A completed child run makes the saved result available to its caller.
