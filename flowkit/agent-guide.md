---
name: flowkit
description: Start or resume work in a FlowKit instance, delegate a task, follow a roadmap, publish a note, or look up its sources and dependents.
---

# FlowKit

Run commands from the workspace root, or pass `--workspace PATH` before the command. Successful commands return YAML with a `result` field.

1. If the handoff includes a command, run it first. For a new task, use `flowkit context INSTANCE` to discover the available skills and `flowkit context INSTANCE --skill SKILL` to read the chosen skill's instructions and contract. If several independent tasks are open and the request leaves the choice unclear, ask which one to continue.
2. Start a run with `flowkit start INSTANCE SKILL --input 'Goal'`. For a longer brief, use `--input-file brief.md`. Use the skill's contract to identify missing inputs and clarify their meaning. To return to an existing run, use `flowkit resume RUN` to read its checkpoint, current instructions and child results.
3. For planned work, call `roadmap.context` with the instance, entry skill and, when applicable, the work ID from the active state. Read the selected item and its brief. Use `flowkit state INSTANCE active ROADMAP_ROLE` to read the active work and its roadmap together. Save a coordinated change with `flowkit state INSTANCE --save changes.yaml`. For each changed document, supply its `role`, the digest you read in `expected`, and its new `value`. On a conflict, read the documents again before applying the change.
4. Load a local step within the same run through `skill.context`. For a child run, use `flowkit delegate RUN CONNECTION --revision N --input 'Question'`. Follow the caller's instructions about who performs it and pass the returned `worker_command` to that agent. While the parent is waiting, work on the child. When the child finishes, resume the parent and read its current revision before updating it.
5. To publish in another instance, read `flowkit context RECIPIENT --for place` and choose a path under the recipient's placement rules. Run `flowkit place RECIPIENT draft.md --to 'Section/Topic/Title.md'` and keep the exact version from the receipt. Use `graph` to find sources and dependents, `material.get` to read a specific version, and `material.describe` to look up the type or relation.
6. Finish accepted work with `flowkit finish RUN --revision N --result 'Outcome'` or pass `--result-file`. After a revision conflict, read the run again. When retrying an interrupted write, reuse the original `--request-id`.

Use `flowkit operations` to look up required and optional fields. For operations without a shorter CLI command, run `flowkit call OPERATION --args @request.yaml`. If a result contains `view_errors`, inspect the listed files and call `workspace.sync` to finish writing the committed change.
