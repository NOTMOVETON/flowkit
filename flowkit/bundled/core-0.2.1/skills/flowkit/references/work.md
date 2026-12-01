# Work, handoff, and recovery

## Resume or create work

Run these commands in the selected workspace. Replace named arguments with values from the actual project and saved work.

```bash
flowkit work list TARGET --status STATUS
flowkit work show TARGET WORK --state STATE_ID
flowkit work instructions TARGET WORK --state STATE_ID
flowkit state TARGET --state STATE_ID
flowkit roadmap show TARGET PLAN
```

`work show` gives the saved input, exact skill choice, revision and transitions from the current stage. Read a full instruction for a fresh executor. To inspect just the named task part later, add `--pointer /task` where available. If FlowKit returns `selection_changed`, compare the saved route and observed configuration before arranging a new assignment. The history of a previous instruction remains available for diagnosis.

To create work, read the selected brief and workflow's operation passport. Put the actual input in a YAML file as required by the workflow. Use a YAML literal scalar when a workflow accepts Markdown text. Preserve any supplied material references by ID and version. For a plan-bound slot:

```bash
flowkit work create TARGET --workflow WORKFLOW --project SOURCE --skill OCCURRENCE \
  --id WORK --input-file assignment.yaml --state STATE_ID --revision 1 \
  --plan PLAN --item ITEM --plan-revision 1
```

Use the observed revisions and approved IDs. Use `--new-state TYPE` in place of `--state ... --revision ...` when the project authorizes that dynamic state type. A create response gives the state and work IDs, initial stage and effective ownership. An independent executor receives those identifiers, the original project and the expected handoff. The agent environment manages the worker.

## Apply a transition

```bash
flowkit work begin TARGET WORK --state STATE_ID --revision 2
flowkit work advance TARGET WORK ACTION --state STATE_ID --revision 3 --input-file observation.yaml
flowkit work finish TARGET WORK --state STATE_ID --revision 4 --plan-revision 2 --result-file result.yaml \
  --request-id finish-work-42
```

The project's workflow determines valid stages, action names, input/output fields and whether a plan is written. Start by reading the current condition. Perform external work using the appropriate local tool, then save actual evidence with the applicable transition. For workflows requiring a human decision, wait for that response, name the author of the decision in the required data, and preserve the exact presented revision.

Plan changes have an independent revision. Use `roadmap next` to obtain a candidate, then select and create or resume the corresponding work explicitly. Use `roadmap add`, `roadmap update`, `roadmap reorder` and `roadmap replace` for approved edits. To change ordinary state, read it and use `state replace TARGET STATE_ID --revision N --input-file state.yaml`.

## Recover

Record a request ID for a mutation whose result might need recovery. A repeat with identical effect arguments and input bytes returns the original result. It can come from another session or use another output format. When the original outcome is uncertain without a request ID, read work, plan and material before making another change. If a committed write has pending paths, `workspace sync` retries the file projections. When it reports a manual edit conflict, preserve and reconcile that edit with the recorded result before replacing either copy.
