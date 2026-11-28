---
name: flowkit
description: Work in a FlowKit instance. Find the right skill for a request, start or resume a run, delegate work, follow a roadmap, or read and publish materials.
---

# FlowKit

## Purpose and capabilities

FlowKit gives an agent the instructions, assignment, contracts, project context, and available next operations for a workflow. It resolves them from installed extensions and registered instances and keeps progress across sessions. The agent reads that context and performs the work. This skill contains the baseline operating instructions; obtain the selected workflow's instructions and project context through the commands below.

Use FlowKit to discover a project's skills, start or resume an assignment, apply a local skill, delegate a configured call, follow a roadmap, save project state, and read or publish versioned materials.

## Calling FlowKit

Run from the initialized workspace or put `--workspace PATH` before the command. CLI shortcuts cover common actions; any operation accepts a YAML mapping or an argument file:

```bash
flowkit --workspace WORKSPACE context INSTANCE
flowkit --workspace WORKSPACE call OPERATION --args @request.yaml
```

Commands return readable Markdown, including ordinary query results, write confirmations, and errors. Use `--format yaml` before the command for structured responses with `ok` and `result`, or `error` on failure. Context queries use compact structured context in this mode. Use `flowkit COMMAND --help` for flags, `flowkit operations` for operation fields, and `flowkit schema NAME` for schemas.

Keep ordinary responses focused on the assignment and its result. Use `--full-context`, `--trace`, and `flowkit trace ID --details` when diagnostic records are explicitly requested. For a write whose response was lost, replay its original `--request-id` with the same operation and arguments. If a committed write reports `view_errors`, fix the reported file issue and call `workspace.sync`.

## Select an instance and read its instructions

1. Use the workspace and instance supplied in the request or handoff. In a fresh session without an instance ID, run `flowkit instances` and match the project by its ID, exact extension version, and directory. Resolve the choice if several instances fit. If a run ID is supplied, begin with `flowkit resume RUN`.
2. Run `flowkit context INSTANCE` for the project overview, available skills, current work, plans, materials, and detail commands. Use `flowkit context INSTANCE --section SECTION` for the complete `project`, `instructions`, `skills`, `connections`, `work`, `plans`, `runs`, or `materials` section. Use `flowkit context INSTANCE --source SOURCE` to read an exact source ID returned in that context; it does not accept an arbitrary path. These detail selectors cannot be combined with `--skill` or `--for`.
3. Select a skill from its description, then run `flowkit context INSTANCE --skill SKILL` to read its instructions, input/output contract, available calls, and project context.
4. For instruction lookup, instance and skill are enough. Use direct `skill.context` with `input` to preview a concrete payload. Within a run, `{run: RUN, skill: SKILL}` reads a permitted local skill. Follow the run's available operations: a catalog run keeps its selected skill and uses a configured `run.call` to execute another skill; a Markdown process may permit a local step in the same run.

For setup, `flowkit init DIR` initializes a workspace and installs bundled core. `flowkit install PATH` installs a directory containing `extension.yaml`; `extension.list` lists exact installed package IDs. Register an existing `instance.yaml` or its directory with `flowkit register PATH`. Create a new instance with `flowkit create EXTENSION@VERSION ID PATH`, optionally adding `--project PATH`. Install changed package content under a new version.

## Put the actual assignment in the input

Starting or delegating a run records the assignment in its actual `input` or `input_file`. An instruction lookup, a task mentioned only in conversation, or a generic instruction to follow the workflow does not supply that assignment.

Preserve the person's explicit wording where it defines the outcome, scope, constraints, questions, accepted decisions, and deliverables. If shortening a long request, retain those details and the relevant exact source references. For a child, carry its assigned portion of the objective, applicable constraints, and the evidence it needs. Follow the returned contract for named fields and types; let FlowKit fill configured bindings.

```bash
flowkit start INSTANCE SKILL --input 'Actual assignment, scope, and constraints'
flowkit start INSTANCE SKILL --input-file brief.yaml
```

Use `--input` for text, `--input-file brief.md` for a longer text brief, or `--input-file brief.yaml` for contract fields. Direct operations accept an `input` mapping and can attach already published materials with `materials: [{id: NOTE, revision: N}]`.

## Resume, delegate, and complete work

- **Resume:** execute the supplied `worker_command` or run `flowkit resume RUN`. Read the saved input, status, checkpoint, current instructions, and child results before continuing.
- **Delegate:** inspect the connection using its returned describe query. From a run, call `connection.describe` with `{run: RUN, connection: ALIAS}`; from instance scope use `{instance: INSTANCE, caller_skill: SKILL, connection: ALIAS}`. Read the target contract and caller instructions, prepare the actual child assignment, then call `flowkit delegate RUN ALIAS --revision N --input-file child.yaml` or use `--input` for text.
- **Execute a child:** delegation creates its run. Give the assigned worker the returned `worker_command` through the agent environment so it loads its own context. Follow the returned caller instructions. The parent normally waits; direct `run.call` with `wait: false` permits independent parent work when the workflow allows it. After completion, reload the parent context and review the child's result and materials against its assignment.
- **Checkpoint:** call `run.checkpoint` with `{run: RUN, revision: N, note: TEXT}` to record progress, exact inputs, open issues, and a next action.
- **Ask and continue:** call `run.pause` with `{run: RUN, revision: N, question: TEXT}` when an answer is needed, then `run.resume` with `{run: RUN, revision: N, answer: TEXT}` after it arrives. The CLI shortcut `flowkit resume RUN` reads context.
- **Finish:** for catalog or Markdown runs, complete the work and children, then use `flowkit finish RUN --revision N --result 'Result'` or `--result-file result.md` / `result.yaml` according to the output contract. Direct `run.finish` can attach published material versions through `materials`. For a YAML state-machine run, take the completion action listed in its context with `run.advance`.

Use the current revision for every run mutation. The latest mutation returns it; call `run.get` when needed. Child completion can change the parent's revision. After a stale revision error, reload and check the current state before retrying.

## Follow a roadmap and save project state

Read work and plans through the context section commands or `state`; follow the returned layout roles and operations. A project's local work ID and a CLI run ID are different selectors. Use the work ID with `roadmap.context` and the run ID with `flowkit resume RUN` or `run.get`. Read the active work and relevant roadmap roles together:

```bash
flowkit state INSTANCE active ROADMAP_ROLE
flowkit call roadmap.context --args '{instance: INSTANCE, entry: ENTRY_SKILL, work: WORK_ID}'
flowkit call roadmap.context --args '{instance: INSTANCE, entry: ENTRY_SKILL, mode: next}'
```

`flowkit state INSTANCE` reads `active` by default. `roadmap.context` defaults to `mode: resume`: it selects open work, returns `choices` when several records match, or selects the first available plan item if there is no open work. Use `work` to resolve a choice; `mode: next` without `work` selects the first available plan item directly. Read the selected item, step, and exact `task_material` before acting.

To save state and roadmap changes together, prepare a YAML list with each document's `role`, `expected` digest from the read (`null` for a new file), and entire updated `value`. Run `flowkit state INSTANCE --save changes.yaml`. If a digest changed, reread and reconcile before retrying.

## Read and publish materials

Read the instance context for its project map, roles, and exact note references. A map indexes files; only entries with a matching note header and exact reference, and published note revisions, participate in `read` and the material graph. Plain file entries and Markdown links do not create graph edges. Use `context INSTANCE --source SOURCE` for an allowed ordinary source file returned in context. `material.list` with `{instance: INSTANCE}` lists current workspace-store revisions. Read a supplied or selected note at its exact version:

```bash
flowkit read INSTANCE NOTE@VERSION
flowkit graph INSTANCE NOTE@VERSION --direction incoming --relation core.based_on
flowkit call material.describe --args '{instance: INSTANCE, type: core.note, relations: true}'
```

`read` and `graph` use `ID@VERSION`; direct read/graph arguments use `{id, revision}`, while project documents and relation targets use `{id, version}`. Graph edges identify their own source and target revisions. Read those exact notes before asserting a relationship. A version suffix on a type or relation identifies the extension version defining it.

Use explicit, versioned `relations` to connect material notes; read each exact target and the relation definition before choosing the direction. Use `core.note` for general Markdown or look up a domain type and follow its instructions and `attributes_schema`. `material.describe` accepts exactly one scope: `instance`, `run`, or `extension`. Request `relations: true` to inspect relation definitions. Read exact targets, choose relations whose direction and meaning the content supports, and use returned versioned relation IDs.

When publication is requested, obtain the destination rules and selected type's instructions, then publish a nonempty Markdown draft:

```bash
flowkit context INSTANCE --for place --role ROLE --type TYPE
flowkit place INSTANCE draft.md --to 'Allowed directory/Title.md' --role ROLE --type TYPE
```

Placement needs a directory role and a file reference for the instance's map role. `--to` is relative to the recipient instance and must fit an allowed directory. Put required attributes and relations in front matter or `--metadata metadata.yaml`. FlowKit assigns the ID and version, updates the map, and archives the note. Report the exact reference returned.

To revise a placed note, keep its destination, ID, and exact type; set `based_on` to the version read and omit `version` and `revision` from the draft. The map and front matter must agree for a file-snapshot note. On a conflict, read the current version and reconcile before retrying.

Use `material.add` with `{instance: INSTANCE, path: draft.md}` or a `run` owner when the workflow calls for a workspace-store export. Supply exactly one owner and a Markdown file with front matter, its type, required fields, and a nonempty body. To revise an export, keep its ID and type and set `based_on` to the current version. Preserve the returned `id` and `revision` for handoff.

## Detailed references

The baseline above is self-contained. Inspect these files for expanded examples and operation details:

- [Runs and delegation](references/runs.md): instruction lookup, assignment contracts, worker handoff, revisions, and completion.
- [Workspaces and project state](references/workspaces.md): setup, instance selection, roadmaps, coordinated state writes, and diagnostics.
- [Materials](references/materials.md): exact note versions, relation semantics, publication metadata, and exports.
