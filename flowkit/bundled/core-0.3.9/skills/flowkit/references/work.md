# Work trees, assignment handoffs, and recovery

## Continue or create work

Start with `flowkit work overview PROJECT`: it summarizes work and plans without requiring you to read the entire tree. A conversation may cover several work items. Use `work show PROJECT WORK` for the selected item, `work instructions PROJECT WORK` for its saved assignment, `work list PROJECT` for root items and their children, and `roadmap show PROJECT PLAN --item ID` for a single outcome in a plan. Use `work history PROJECT WORK` only when you need past revisions. If it is unclear which work to resume, name the specific questions still open in the relevant branches and ask which to pursue.

Save a work item when you need to return to its question or result, or hand it off. One sentence is enough: what is known now and what question comes next. When the situation changes materially, replace it with `work update PROJECT WORK --revision N --situation TEXT`. Pause work that has started with `work defer PROJECT WORK --revision N --note TEXT`, and resume it with `work start PROJECT WORK --revision N`. Take `N` from the latest response or overview. A plan item can refer to an existing work ID through the `work` field in the input to `roadmap add` or `roadmap update`. Do not duplicate the work item's current state in the plan.

```yaml
title: Check the new index
description: Measure how long it takes to index long notes.
main_question: Does the index update finish within the time limit?
questions:
  - What input is representative of a long note?
  - How long did the update take?
current_state: Two sample notes and an update time limit are available.
```

Create a root item with `flowkit work create PROJECT --input-file work.yaml`. For a separate child outcome, use the same command with `--parent PARENT_WORK`. Keep the returned ID. The parent must belong to this project's work tree. Review and refine the ordered list of questions as the work progresses.

## Hand off an assignment

Use `skill children PROJECT PATH`, then read `skill brief PROJECT PATH` for the selected child path or an additional view such as `skill view PROJECT PATH contract`. Check the scope, inputs, costs, authority, and expected result. If separate execution is unnecessary or unauthorized, do not launch an agent. Create a child work item when the assignment needs a result of its own, and save the assignment, for example:

```yaml
title: Check the sample marker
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
  result: Return the text and say whether it matched byte for byte.
  return: Report the result to the parent and save it in this work item.
```

Replace `PROJECT` and `ID@VERSION` with the project ID and the exact reference to the published material. Use the full path to the skill application in the source project. The selected skill and its direct attachment may declare required input names; the assignment's optional `required_inputs` field adds to them. Each input contains exactly one of `text`, `data`, or `material`. For `material`, the response includes the full published Markdown.

Save the YAML with `flowkit work create PROJECT --parent PARENT_WORK --input-file assignment.yaml` or `flowkit work update PROJECT WORK --revision N --input-file assignment.yaml`. The worker runs `flowkit session open PROJECT --parent PARENT_SESSION`, then reads `flowkit work instructions PROJECT WORK --session CHILD_SESSION`: the response contains the assignment and all its inputs. Do not ask the worker to reread what the new session already provided. Launch the worker through your own agent environment. Give the worker the workspace, project, work ID, and immediate parent session key rather than the entire conversation. A saved assignment is not proof that the worker was launched. Return the exact result to the same parent. Route blocking questions and their resolutions through the same chain. For an external assignment, reply in the requester's language and prepare the material for publication in the owning project's language.

## Close, cancel, and recover work

```bash
flowkit work start PROJECT WORK --note "Measuring update times"
flowkit work update PROJECT WORK --revision N --situation "Waiting for a longer note to measure"
flowkit close WORK --project PROJECT --revision N --note "The update finishes within the time limit"
```

Successful closure returns the work ID, final status, saved result, and revision. Use this response when handing back the result. Include exact references to materials that will need to be found again. To cancel explicitly with `cancel`, give the reason with `--note`. Both closure and cancellation check for open descendants. Closed branches remain accessible by short ID. If the response was lost, retry with the same request ID and inputs. To verify the recorded change, use `work show` or `work history`. If the on-disk files have not been fully written, use `workspace sync`.

If a new project needs to track work, declare the path in the project template's `resources.work_tree`. `project create` writes an empty tree there (`{format: 2, works: {}}`); the package does not supply a tree. This file stores only the current revision. Keep workspace snapshots for history. Older format 1 trees keep their history in place. For an instance with older state files, `flowkit work migrate PROJECT` moves supported records into the new tree and preserves the original records and their evidence. When changing an existing installation, start with a verified copy. See [upgrading the package and CLI](upgrades.md).
