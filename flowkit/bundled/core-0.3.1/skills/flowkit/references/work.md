# Work trees, handoff and recovery

## Resume or create work

Run `flowkit work list PROJECT` to inspect active roots and their children. Read an item by its short ID or its unambiguous title path. A work record preserves its title, description, main question, ordered questions, status, and a line describing the current situation. Use `flowkit work history PROJECT WORK` to see how they changed.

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

Read the child skill's brief. Pass the selected work ID, applicable project and skill path, and the expected evidence. The executor reads `work show PROJECT WORK` and `skill instructions PROJECT OCCURRENCE`. It can ask FlowKit for additional material as needed. Separate sessions can contribute to the same item. Create a child item when a separate result requires its own state.

## Finish, cancel and recover

```bash
flowkit work start PROJECT WORK --note "Measurements in progress"
flowkit work update PROJECT WORK --revision N --situation "Waiting for longer sample"
flowkit close WORK --project PROJECT --revision N --note "Measured time meets the budget"
```

The successful close reply gives the work ID, terminal status, stored outcome and revision. Use that reply for your handoff. Record exact material references for results that must be retrievable. An explicit `cancel` takes the reason in `--note`. Both completion and cancellation check for open descendants. Closed branches remain available by short ID. Recover a lost reply using the same request ID and inputs; query `work show` or `work history` to inspect a committed change. Use `workspace sync` for a pending file projection.

An instance opts into the tree with `resources.work_tree`, an instance-relative YAML file. For an instance with older saved state files, `flowkit work migrate PROJECT` captures the supported legacy records in the new tree and retains the original records and their evidence. Migrate from a verified copy when changing an existing installation. [Package and CLI upgrades](upgrades.md)
