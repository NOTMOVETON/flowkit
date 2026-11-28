---
name: flowkit-discussion
description: Develop a topic into a working concept in FlowKit, using configured connections when outside input could affect the outcome.
---

# FlowKit discussion

Use `flowkit operations` to discover operation inputs. Put arguments in a YAML file and call `flowkit --workspace PATH call OP --args @request.yaml`. FlowKit prints the response as YAML.

Use `instance.context` to find current connections and saved runs. Open a discussion with `run.start`, passing the instance and the topic through `input` or `input_file`. To continue work as its worker, read `run.context` and follow the current state instructions. Use the latest run revision for each mutation. Record progress with `run.checkpoint`. Use `run.pause` when a decision requires the user's answer and `run.resume` when the answer arrives.

Turn the conversation into a concept that records the proposal, reasoning, and open questions. Attribute claims and decisions to their sources. Preserve the distinction between a draft and a decision the user actually made.

If outside input could change the proposal, inspect the brief connection descriptions. Use `connection.describe` for a suitable connection to obtain its caller instructions and effective input/output schemas. Prepare an `input_file` matching its input schema. Use `run.call` with the connection alias and optional pinned materials, then follow the returned caller instructions and handoff command. Connection edits apply to new calls. After the child completes, read fresh parent context and review its result and pinned materials. When a suitable connection is unavailable, use the available tools to investigate the question and surface consequential gaps.

Save the concept as Markdown with YAML frontmatter and register it with `material.add` for the run. Use `justified_by` to cite material you actually relied on.

```yaml
---
type: discussion.concept
title: Pilot design for a shared intake queue
relations:
  - relation: justified_by
    target: evidence-id
    revision: 1
---
```

Each relation must pin the target material ID and its exact consulted revision. Use both in `material.get` to read the evidence. FlowKit assigns IDs to new materials and stores every revision as an immutable snapshot. To update a concept, keep its `id` and set `based_on` to the current revision. FlowKit allocates the next revision and earlier snapshots remain readable by their original references.

Complete using `run.advance` with action `complete`, a `summary` in `result`, and a reference to the registered concept in `materials`, such as `{id: concept-id, revision: 1}`.
