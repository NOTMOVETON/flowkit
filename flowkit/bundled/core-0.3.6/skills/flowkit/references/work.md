# Work trees, handoff and recovery

## Resume or create work

Start with `flowkit work overview PROJECT`. One conversation can touch several items. Use `work show PROJECT WORK` for a single item, `work list PROJECT` for roots with children and `roadmap show PROJECT PLAN --item ID` for one planned result. Use `work history PROJECT WORK` only if you need past revisions.

Keep one sentence on what is true now and which question comes next. Replace it with `work update PROJECT WORK --revision N --situation TEXT` at a meaningful change. To pause ongoing work use `work defer PROJECT WORK --revision N --note TEXT`; resume with `work start PROJECT WORK --revision N`. Take N from the last reply or overview. A roadmap item can refer to an existing work ID via `work` in the input to `roadmap add` or `roadmap update`. Do not repeat its current state in the plan.

```yaml
title: Verify the new index
description: Measure the time required to index long notes.
main_question: Does the index meet the update budget?
questions:
  - Which inputs represent a long note?
  - What update time did we observe?
current_state: Two sample notes and the update budget are available.
```

Create the root with `flowkit work create PROJECT --input-file work.yaml`. For an independent follow-up use the same command with `--parent PARENT_WORK`. Keep the returned ID. The parent must belong to this project's tree. Read or revise the ordered questions as work progresses.

## Handoff

Inspect `skill children PROJECT PATH`, then the selected occurrence's brief or an additional view such as `skill view PROJECT PATH contract`. Match scope, inputs, cost, authority and expected result before deciding to delegate. If the operation is unnecessary, do not launch an agent. Create a child work item when the assignment needs its own outcome, then save an assignment like this:

```yaml
title: Verify the fixture marker
description: Compare the marker byte for byte with the expected text.
current_state: The marker and reference observations are ready.
assignment:
  skill: create-marker.check
  required_inputs: [observations]
  inputs:
    path: {text: blue.txt}
    expected: {text: BLUE}
    comparison:
      data: {encoding: UTF-8, trailing_newline: false}
    observations:
      material: {instance: PROJECT, ref: ID@VERSION}
  result: Return the text and whether it matched byte for byte.
  return: Report the result to the parent and save it on this work item.
```

Replace `PROJECT` and `ID@VERSION` with the published material's exact reference. Use the complete skill occurrence path within the source project. The chosen skill and its direct connection can declare required input names. The optional `required_inputs` in the assignment adds to those names. Each input contains one of `text`, `data` or `material`. The material form includes the complete published Markdown in the response.

Save the YAML with `flowkit work create PROJECT --parent PARENT_WORK --input-file assignment.yaml` or `flowkit work update PROJECT WORK --revision N --input-file assignment.yaml`. The executor opens `flowkit session open PROJECT --parent PARENT_SESSION` and reads `flowkit work instructions PROJECT WORK --session CHILD_SESSION`. The response contains the assignment and all its inputs. Launch through your own agent environment. Give the worker its project, work ID, workspace and parent session; not an unfiltered conversation. A saved assignment is not evidence that a worker ran. Return the exact result to the same parent. A blocked decision and its answer travel along this chain.

## Finish, cancel and recover

```bash
flowkit work start PROJECT WORK --note "Measurements in progress"
flowkit work update PROJECT WORK --revision N --situation "Waiting for longer sample"
flowkit close WORK --project PROJECT --revision N --note "Measured time meets the budget"
```

The successful close reply gives the work ID, terminal status, stored outcome and revision. Use that reply for your handoff. Record exact material references for results that must be retrievable. An explicit `cancel` takes the reason in `--note`. Both completion and cancellation check for open descendants. Closed branches remain available by short ID. Recover a lost reply using the same request ID and inputs; query `work show` or `work history` to inspect a committed change. Use `workspace sync` for a pending file projection.

When a new project needs tracked work, declare its path under `resources.work_tree` in the project template. `project create` writes the empty `{format: 2, works: {}}` there; the package does not ship a tree. Only the current revision is stored in this file. Keep the workspace snapshots for history. Older format 1 trees retain their history in place. For an instance with older saved state files, `flowkit work migrate PROJECT` captures the supported legacy records in the new tree and retains the original records and their evidence. Migrate from a verified copy when changing an existing installation. [Package and CLI upgrades](upgrades.md)
