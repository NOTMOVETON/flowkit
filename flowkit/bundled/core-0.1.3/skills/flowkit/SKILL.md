---
name: flowkit
description: Work in a FlowKit instance. Find the right skill for a request, start or resume a run, delegate work, follow a roadmap, or read and publish materials.
---

# FlowKit

## Purpose

FlowKit is a local tool created to give agents the instructions and context they need for each step of a workflow. Ask FlowKit for the available skills, an assignment's instructions, its inputs, the next planned step, or the rules for publishing a result. FlowKit resolves these from the configured extensions and instances and tracks progress across sessions. The agent follows the returned instructions and performs the work.

## What you can do

| Task | Ask FlowKit | Detailed instructions |
| --- | --- | --- |
| Find or set up a project | `instances` lists registered instances. Use `init`, `install`, and `create` or `register` for setup. | `flowkit guide workspaces` |
| Work on an assignment | `context` lists skills or returns a selected skill's instructions. `start` records an assignment, `resume` returns its context, and `delegate` creates a worker assignment. | `flowkit guide runs` |
| Follow a project plan | `roadmap.context` returns the selected work, its task and step. `state` reads or saves the related project records. | `flowkit guide workspaces` |
| Read or publish notes | `read` returns an exact note version, `graph` returns its relationships, and placement context supplies publishing instructions. | `flowkit guide materials` |

## How to call it

Run from the initialized workspace or put `--workspace PATH` before the command. Use a CLI shortcut when available. For a named operation, use `call` with a YAML mapping or an argument file.

```bash
flowkit --workspace WORKSPACE context INSTANCE
flowkit --workspace WORKSPACE call OPERATION --args @request.yaml
```

Instruction queries return readable instructions and context. Other commands return YAML with `ok` and `result`, or `error` on failure. Use `--format yaml` when a script needs structured context. Ask `flowkit guide TOPIC` for the command and scenario instructions listed above, `flowkit COMMAND --help` for flags, `flowkit operations` for operation arguments, and `flowkit schema NAME` for schemas.

## Common workflows

### Find instructions and start work

1. Use the instance given in the request, or run `flowkit instances` to identify it by its project directory. Run `flowkit context INSTANCE` to get its available skills. Ask which instance to use if several fit.
2. Select a skill by its description. Ask `flowkit context INSTANCE --skill SKILL` for its instructions, contract, available calls and project context. Use the content returned by FlowKit for the next step. The instance and skill suffice for instruction lookup. Add `input` to `skill.context` when previewing a concrete payload.
3. Start tracked work with `flowkit start INSTANCE SKILL`. Pass the assignment as `--input` for text or use `--input-file` or `call` for structured fields. Keep the user's wording when it is precise. When shortening it, preserve the outcome, scope, constraints, accepted decisions, and relevant exact source references. Follow the contract for named fields and let FlowKit fill configured bindings.

### Resume, delegate, and finish

- **Resume.** Run `flowkit resume RUN` or execute the supplied `worker_command`. FlowKit supplies the saved assignment, instructions, project context and child results.
- **Delegate.** Ask `connection.describe` using the query returned for an available connection. Follow its contract and caller instructions, then run `flowkit delegate RUN ALIAS --revision N --input 'Child assignment'` or pass an input file. Preserve the relevant goal, constraints and exact sources. The agent environment launches the worker with the returned `worker_command`, which asks FlowKit for its own context.
- **Save or finish.** Use the revision returned by the latest mutation. Ask `run.get` for the current revision when needed. Save progress with `run.checkpoint` or a question with `run.pause`. Use `finish` and the required result for catalog or Markdown runs. For a state-machine run, use the completion action supplied in its context with `run.advance`.

### Publish a note

When the user requests publication, ask `flowkit context INSTANCE --for place` for the destination rules. Add `--type TYPE` to receive the type's instructions. Publish with `flowkit place INSTANCE DRAFT --to PATH` and report the exact reference returned. To read it later, use `flowkit read INSTANCE ID@VERSION`.
