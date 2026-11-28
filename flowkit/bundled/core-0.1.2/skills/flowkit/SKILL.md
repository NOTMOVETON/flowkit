---
name: flowkit
description: Work in a FlowKit instance. Find the right skill for a request, start or resume a run, delegate work, follow a roadmap, or read and publish materials.
---

# FlowKit

Run from the workspace root or put `--workspace PATH` before the command. Read `ok` and `result` in the YAML response. Use the instance named in the request, or check `.flowkit/views/instances/` for its registered configuration path. Ask which instance to use if several fit.

## Choose the operation

- **New work.** Run `flowkit context INSTANCE`, choose a skill by its description and load it with `flowkit context INSTANCE --skill SKILL`. This lookup takes the instance and skill. Follow the returned instructions and input contract. Use `flowkit start INSTANCE SKILL` to track the work as a run. [Runs and inputs](references/runs.md)
- **Existing run or worker handoff.** Execute the supplied `worker_command` or run `flowkit resume RUN`. Read the saved assignment, current revision, instructions and child results before continuing. [Resume and checkpoint](references/runs.md#record-progress-and-finish)
- **Delegate.** Use a connection listed for the current skill. Read `connection.describe` for its contract and caller instructions, then use `flowkit delegate RUN ALIAS --revision N` with the child's assignment. Pass the returned `worker_command` to the worker so it can load its own context. Read the parent's latest revision after the child returns. [Delegation](references/runs.md#choose-how-to-execute-the-work)
- **Set up or plan work.** Use `init DIR` and `install PACKAGE_DIR` for setup, then `create EXTENSION ID PATH` or `register PATH`. Use `roadmap.context` to select or resume planned work. Read related state roles together and use their returned digests when saving. [Workspaces and plans](references/workspaces.md)
- **Read or publish materials.** Use `read INSTANCE ID@VERSION` for an exact version and `graph INSTANCE ID@VERSION` to find its sources or dependents. Before publishing, read `context INSTANCE --for place` and the type requirements. Use `place INSTANCE DRAFT --to PATH` and report its exact returned reference. [Materials and relationships](references/materials.md)

## Supply the assignment and keep state

For a run or delegated worker, put the user's objective in `input` when the assignment needs to travel with the run. Preserve the user's wording when it is already precise. If you shorten it, keep the requested outcome, scope, constraints, accepted decisions and exact source references that the recipient needs. Use `--input` for text and `--input-file` or `call` for structured fields. Follow the contract for named fields and let FlowKit supply configured bindings. An instruction lookup uses `instance` and `skill`. Supply `input` to that lookup when previewing a particular payload.

Use the latest `revision` for changes. Use `run.checkpoint` to save progress or `run.pause` to record a question for the user. Complete a catalog or Markdown run with `finish` and the result required by its contract. For a state-machine run, use the completion action returned in its context with `run.advance`. Look up exact arguments with `flowkit operations`, `flowkit COMMAND --help` or `flowkit schema NAME`. Use `flowkit call OPERATION --args @request.yaml` for longer structured requests.
