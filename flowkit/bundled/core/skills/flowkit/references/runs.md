# Run and delegation reference

Run commands from the workspace root or put `--workspace PATH` before the command. Use `flowkit operations` for the required and optional operation fields and `flowkit COMMAND --help` for shortcut flags. Call operations directly with `flowkit call OPERATION --args '<YAML mapping>'` or `--args @request.yaml`.

## Find the right instructions

- Use `flowkit instances` (`instance.list` with no arguments) when the instance is not identified. Select it from the returned IDs, exact extension IDs, and directories.
- Use `flowkit context INSTANCE --section SECTION` for a complete project, instructions, skills, connections, work, plans, runs, or materials section. Use `--source SOURCE` for an exact permitted source ID listed in context. These selectors are separate from `--skill` and `--for`.
- Start with `flowkit context INSTANCE` (`instance.context` with `{instance: INSTANCE}`) to identify the instance's available skills, project files, and existing runs. If several instances match, resolve the choice before starting work.
- Read the selected skill with `flowkit context INSTANCE --skill SKILL` (`skill.context` with `{instance: INSTANCE, skill: SKILL}`). For an instruction-only lookup, supply just those selectors and read the returned instructions and contract. Within a run, `skill.context` with `{run: RUN, skill: SKILL}` reads a permitted local skill. A catalog run keeps its selected skill and executes another skill through a configured `run.call`; a Markdown process may allow a local step in the same run.
- To inspect an available call by alias, use the `describe` operation and arguments returned with the connection. From a run this is `connection.describe` with `{run: RUN, connection: ALIAS}`. From instance scope use `{instance: INSTANCE, caller_skill: SKILL, connection: ALIAS}`. Read the target contract and any caller instructions before preparing the child input.

FlowKit holds the run state and returns the instructions, assignment, contracts, project text, and next operations through its commands. Commands return readable Markdown by default, including queries, writes, and errors. For scripts, put `--format yaml` before the command to request the compact structured context. Use `--full-context` for the complete diagnostic YAML response, and `run.get` when a script needs the current run revision.

## Carry the objective into the run

When starting or delegating work, put the person's objective in the actual `input` or `input_file`. Preserve the person's explicit wording where it defines the task, including scope, constraints, questions, and requested deliverables. For a child, send the assigned portion of the objective and the constraints that still apply, with the evidence and exact references it needs. Use the skill's returned input contract to find missing information.

For a text input, use `--input 'Objective text'` or `--input-file brief.md` for a longer Markdown brief. When the contract calls for named fields, use `--input-file brief.yaml` or an `input` mapping in the direct operation. Put the wording into the relevant fields and supply the other contract fields and types as requested. Leave configured bindings to FlowKit. Use a direct operation with `materials: [{id: NOTE, revision: N}]` when the worker needs attached, already published versions.

## Choose how to execute the work

| Situation | Command or operation |
| --- | --- |
| Begin a new independent task | `flowkit start INSTANCE SKILL` with the prepared input when applicable. |
| Continue a known run or take a worker handoff | Use the supplied `worker_command` or `flowkit resume RUN` to read `run.context`. Read the run status, saved input, checkpoint, and child results before acting. |
| Read a permitted local skill within the current task | Load it through `skill.context` with the run and skill; use the run's available operation to execute it. |
| Give a configured call its own run and result | `flowkit delegate RUN ALIAS --revision N` with the prepared input when applicable. This calls `run.call`. |

Delegation creates a child and normally makes the parent wait for it. Use direct `run.call` with `wait: false` when the workflow permits parent work to continue independently. Follow the returned `caller` card and give the assigned worker the returned `worker_command`, which opens the child's own context. Once the child completes, read the parent context again and review the child's result and materials against the assignment.

## Record progress and finish

- Use the current `revision` for every run mutation. A child finishing can change the parent's revision. If a revision is stale, reload the run and check its state before deciding whether to retry. Read `run.get` explicitly when the current revision is needed for a script. Use the original `--request-id` and arguments when replaying a write whose response was lost.
- Call `run.checkpoint` with `{run: RUN, revision: N, note: TEXT}` to save progress and a next action. Include the exact inputs, open issues, and what to do on return.
- Call `run.pause` with `{run: RUN, revision: N, question: TEXT}` when an answer is needed. Once it arrives, call `run.resume` with `{run: RUN, revision: N, answer: TEXT}`. The CLI shortcut `flowkit resume RUN` reads context.
- Use `flowkit finish RUN --revision N` when a catalog or Markdown run is complete and its children have finished. Supply `--result` for text or `--result-file` for a Markdown or YAML result according to the output contract. Use direct `run.finish` to attach published material versions through `materials`. For a YAML state-machine run, take the completion action listed in `actions` with `run.advance`.

## Route an architecture request in Portal

For the Portal instance, take the request “Review the timeout-retry architecture for restart safety. Keep the review to request creation.” Read the instance context and the `flowkit-slate` routing skill. If the work needs a new routing run, start it with `--input-file objective.yaml` and put the request in the contract's `goal` field.

Follow the routing instructions and roadmap to select the discussion work. If an existing run already owns it, open that run. When its current skill grants `review-architecture`, inspect the connection and pass the restart-safety question, request-creation scope, and exact scenario and proposal versions in the review contract. The instance's skill catalog, instructions, and roadmap supply the routing decisions.

Use `flowkit guide workspaces` for instance selection and project state, `flowkit guide materials` for notes and publication, and `flowkit operations` for operation fields.
