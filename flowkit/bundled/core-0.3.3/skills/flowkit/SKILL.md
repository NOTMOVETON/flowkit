---
name: flowkit
description: Use FlowKit to find project instructions, start or resume saved work, coordinate an assigned collaborator, and read or publish exact material versions.
---

# Work with FlowKit

FlowKit delivers a project's declared instructions, assignments, and information in readable answers. It manages saved work, plans, and versioned materials while you carry out external work using your agent environment.

Find the workspace and instance specified by the user or handoff. Run from that workspace or put `--workspace PATH` before the command. `flowkit instances` lists registered IDs, exact packages, paths, and entry commands. Match the project before acting. `flowkit operations` lists public operations, and `flowkit operations NAME` and `flowkit COMMAND --help` show inputs and errors. Use the default readable output for ordinary work and global `--format yaml` when you need fields such as the session key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.

## Open the project and select the instruction

- Open a session with `flowkit session open PROJECT`. Read the project route, the FlowKit guide, the inherited space rules and the project baseline in the first reply. Add `--context` when you need the project entry, including navigation and current work. Pass the returned `--session KEY` on subsequent commands. `flowkit context PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION 'FILE#/POINTER'` reads an exact installed resource or assembly.
- `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header` describes a choice, `skill brief` gives its input and result, and `skill describe` reads both. Use the full path from the catalog, including any ancestor qualifier or connection aliases.
- A fresh executor reads the selected occurrence with `skill instructions PROJECT OCCURRENCE`. A named part such as `--pointer /task` is available when declared by the extension. For a saved assignment in a project work tree, use `work instructions PROJECT WORK` with your own session key.
- Check the active work tree on entry. If the person says “continue” without specifying a branch, name the concrete remaining questions and ask which to resume.

## Use the write receipt

A successful project write reports its outcome. Use the returned work ID, status and revision, or the published material reference, to continue. A successful close completes the instruction to close that work. Open a work item again when you need its contents, a newer revision or another agent’s changes. Use `graph` to answer a question about a relationship.

In structured output, `mutation.status` is `saved` for a new change, `unchanged` when the requested state already held, and `replayed` when FlowKit returns the original request's result. The replay refers to the original write. A pending projection requires recovery with `workspace sync`.

## Keep a work tree

Create a work item when its question or outcome needs to be tracked independently. Give it a meaningful title and a one-line situation. Store the main question, description, and ordered questions when known. One conversation can contribute to several items; a work item can use several skills.

```bash
flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates are available"
flowkit work show PROJECT WORK
flowkit work start PROJECT WORK --note "Comparing update times"
flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation "Sample is ready"
flowkit work history PROJECT WORK
```

Read the returned short ID before referring to an item. Use `work update PROJECT WORK --revision N --situation "…"` to save a new observation, and `--questions` to replace the ordered list. Inspect `flowkit operations work.update` for the available fields. For projects with multiple agents, repeat an interrupted request with its original request ID; resolve a stale revision by reading the changed item before writing.

## Handoff and completion

Read the selected occurrence's brief and save the assignment on a work item through `work create` or `work update --input-file`. Include the task, selected occurrence, actual inputs, expected result and return instructions. Give the worker its workspace, project, work ID and immediate parent's session key through the authorized agent environment.

The worker makes two calls. The first opens a session with the source project's base instructions. The second uses its returned session key to read the complete assignment in a single Markdown response.

```bash
flowkit session open PROJECT --parent PARENT_SESSION
flowkit work instructions PROJECT WORK --session CHILD_SESSION
```

Pass `--parent-call CALL` on opening when the worker needs a record of the initiating call. The assignment includes the effective skill and contract and the complete inputs, including the contents of any pinned published materials. A missing required input or unavailable resource makes the command fail. A nested worker uses its immediate parent's session and the ID of its own work. [Work, handoff and recovery](references/work.md)

An active tree includes completed or cancelled children of open branches. An item has four statuses: open, in progress, done, or cancelled. Waiting for evidence or review is a situation on an in-progress item. Record the actual result with `flowkit close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children before closing their parent. Read finished roots with `work list PROJECT --all` or read an exact work ID. The work history preserves earlier situations.

Read the task-specific acceptance rules before closing. A code slice can explicitly require a human decision or permit completion after the agent's checks. When review was requested, keep the slice in progress and record what the human reviewed. Link published results by exact material reference.

## Read and deliver materials

Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources and relationships. Core supplies `core.note` and six directed relations. Domain types and their required properties come from installed packages. Read the selected type and relation rules and cite the precise version actually used. The optional `human_accepted` boolean in `core.note@0.3.3` records explicit human acceptance of the presented content. For supporting types, use `false` or omit it without such acceptance; omit it for unsupported types. An autonomous agent decision does not justify `true`. A new edition must not silently inherit a previous `true`. The CLI stores this statement but does not authenticate a human. For each publication, request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role, template if supplied, and `map_revision` with `place … --map-revision N`. Attach the exact published reference to the work item and record its outcome. `material move` preserves identity, `material rename` publishes a new revision, and `material lineage` records split, merge or replacement. Forward the returned exact reference.

## Change a package selection or update the CLI

- Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact snapshots available. The project keeps its current selection until an upgrade is applied.
- Preview the exact `FROM` and `TO` packages and selected instances with `upgrade preview`. Read affected projects, preserved references, conflicts and any saved work that would lose its bindings. Pass the returned digest and the same inputs to `upgrade apply`. Keep the receipt for a verified return to the previous selection.
- For a new CLI binary, verify the exact artifact from an isolated environment and use `workspace inspect`. When the output identifies a supported legacy schema, stop using the older executable for that workspace and use `workspace adopt --expected-schema DIGEST`. Read the verified backup path and digest before operating on the adapted workspace.

## Set up a workspace or inspect history

`init DIR` creates a workspace with the declared built-in releases and reports the recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR` for a prepared instance. Re-register changed configuration with `--expected-config DIGEST`. Move an instance explicitly with `instance move` and its current digest. Build or edit the needed files in the local environment.

Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan DIGEST` to apply it. Use `--recursive` on both commands to select the project and its registered descendants. Normal FlowKit skill lookups remain available for the whole declared catalog.

`diagnostic report SESSION --output FILE` retrieves recorded commands, outputs, sources and historical snapshots. Use it when the user requests evidence of what FlowKit delivered or committed. For ordinary work, return the outcome, exact result reference, and any unresolved condition.

- [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff and completion examples.
- [Workspace and instruction routes](references/workspaces.md) covers setup, address selection, ancestry and recorded sessions.
- [Materials and publication](references/materials.md) covers exact references, relations, placement and compound completion.
- [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback receipt, compatibility check and backup.
