---
name: flowkit
description: Use FlowKit to find project instructions, start or resume saved work, coordinate an assigned collaborator, and read or publish exact material versions.
---

# Work with FlowKit

FlowKit delivers a project's declared instructions, assignments, and information in readable answers. It manages saved work, plans, and versioned materials while you carry out external work using your agent environment.

Find the workspace and instance specified by the user or handoff. Run from that workspace or put `--workspace PATH` before the command. `flowkit instances` lists registered IDs, exact packages, paths, and entry commands. Match the project before acting. `flowkit operations` lists public operations, and `flowkit operations NAME` and `flowkit COMMAND --help` show inputs and errors. Use the default readable output for ordinary work and global `--format yaml` when you need fields such as the session key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.

## Open the project and select the instruction

- Start a recorded session with `flowkit session open PROJECT --context`. Read the returned entry and pass the returned `--session KEY` on subsequent project commands to record the full chain. `flowkit context PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION 'FILE#/POINTER'` reads an exact installed resource or assembly.
- `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header` describes a choice, `skill brief` gives its input and result, and `skill describe` reads both. Use the full path from the catalog, including any ancestor qualifier or connection aliases.
- A fresh executor reads `skill instructions PROJECT OCCURRENCE` in full. With a saved work ID, use `work show TARGET WORK` for the actual assignment and follow its `work instructions TARGET WORK` command for the saved choice. If you already have the applicable baseline, `--pointer /task` requests only that named part when the selected full view declares it. An explicit full request delivers the whole assembly again.
- Context, skill, state, roadmap, work, material and graph queries read data. Opening a session records observation. A saved assignment requires a separate work creation.

## Save and carry out the actual assignment

Read `work list`, `work show`, `state` and `roadmap list/show/next` to identify the work, state, plan item, current revisions and allowed action. Select exact IDs if several items fit. Preserve the user's actual objective, scope, constraints, required checks and exact source revisions in the input file. Reading a skill or talking about a task does not create or update the saved assignment.

```bash
flowkit work create TARGET --workflow WORKFLOW --project SOURCE --skill OCCURRENCE \
  --input-file assignment.yaml --new-state STATE_TYPE
flowkit work show TARGET WORK
flowkit work instructions TARGET WORK --state STATE_ID
```

Use a configured `--new-state TYPE` or select a reserved slot with `--state ID --revision N`. TARGET owns the work. SOURCE supplies the project and path used to reach the skill, and defaults to TARGET. If the assignment belongs on a plan, supply `--plan PLAN --item ITEM --plan-revision N`. FlowKit records the selection. Carry out the work with tools available in your environment.

For a separate executor, read the selected child contract and save or hand off the actual input, expected result and exact evidence. The authorized agent environment launches the executor. FlowKit returns instructions and records its own calls. Give the worker the workspace, source project, target work and state IDs, and, for recorded causality, the source session and call IDs. The worker opens its own session with `session open SOURCE --parent SESSION --parent-call CALL` and uses its returned key on its calls. The worker reads the saved assignment and full instructions before acting. A nested occurrence alone does not establish a worker or a child session.

## Record the result

- Use the currently allowed `work begin`, named `work advance TARGET WORK ACTION`, or `work finish` and supply the latest state revision. Supply the plan revision when the operation changes a managed plan item. `--input-file` and `--result-file` carry the data described by the transition. A human acceptance records the human's actual decision and the exact presented candidate.
- `state replace` is for ordinary state resources. Managed work changes through its workflow. Use `roadmap add/update/reorder/replace` for authorized plan changes with the current plan revision.
- On a stale revision, read the latest work, plan or map, check whether the intended action still applies, and reconcile before retrying. For a lost response, replay the same action and input bytes with the original `--request-id`. If a result is already committed and reports `publication_pending`, use `workspace sync` to finish its file projection. A new execution would create a second action.

## Read and deliver materials

Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources and relationships. Core supplies `core.note` and six directed relations. Domain types and their required properties come from installed packages. Read the selected type and relation rules and cite the precise version actually used. For each publication, request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role, template if supplied, and `map_revision` with `place … --map-revision N`. Use `work finish --publish-file REQUEST.yaml` when completion and a new material are one result. `material move` preserves identity, `material rename` publishes a new revision, and `material lineage` records split, merge or replacement. Forward the returned exact reference.

## Change a package selection or update the CLI

- Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact snapshots available. The project keeps its current selection until an upgrade is applied.
- Preview the exact `FROM` and `TO` packages and selected instances with `upgrade preview`. Read affected projects, preserved references, conflicts and any saved work that would lose its bindings. Pass the returned digest and the same inputs to `upgrade apply`. Keep the receipt for a verified return to the previous selection.
- For a new CLI binary, verify the exact artifact from an isolated environment and use `workspace inspect`. When the output identifies a supported legacy schema, stop using the older executable for that workspace and use `workspace adopt --expected-schema DIGEST`. Read the verified backup path and digest before operating on the adapted workspace.

## Set up a workspace or inspect history

`init DIR` creates a workspace with the declared built-in releases and reports the recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR` for a prepared instance. Re-register changed configuration with `--expected-config DIGEST`. Move an instance explicitly with `instance move` and its current digest. Build or edit the needed files in the local environment.

Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan DIGEST` to apply it. Use `--recursive` on both commands to select the project and its registered descendants. Normal FlowKit skill lookups remain available for the whole declared catalog.

`diagnostic report SESSION --output FILE` retrieves recorded commands, outputs, sources and historical snapshots. Use it when the user requests evidence of what FlowKit delivered or committed. For ordinary work, return the outcome, exact result reference, and any unresolved condition.

- [Work, handoff and recovery](references/work.md) gives complete work inputs and transition examples.
- [Workspace and instruction routes](references/workspaces.md) covers setup, address selection, ancestry and recorded sessions.
- [Materials and publication](references/materials.md) covers exact references, relations, placement and compound completion.
- [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback receipt, compatibility check and backup.
