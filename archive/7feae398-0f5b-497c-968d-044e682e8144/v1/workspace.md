---
type: core.note@0.1.5
id: 7feae398-0f5b-497c-968d-044e682e8144
version: 1
relations: []
---

# Workspace, state, and materials

- [Two levels of state](#two-levels-of-state)
- [State, roadmaps, slices, and maps](#state-roadmaps-slices-and-maps)
- [Saving project state](#saving-project-state)
- [Materials and versions](#materials-and-versions)
- [Placement](#placement)

## Two levels of state

Create a workspace with `flowkit init DIR`. The primary store is a local SQLite database. FlowKit exports packages and run records as human-readable views under `.flowkit/`. The `workspace.sync` operation rebuilds managed views and reports files it had to preserve because they were edited externally. Use `flowkit instances` for registered instance discovery and the context commands for instructions, assignments, contracts, project files, and available next operations. Agents do not need to browse `.flowkit/` or read exported views. You can read revisions through the CLI. Placement keeps material history in the instance, and `material.add` exports it to the workspace.

The optional `flowkit.yaml` lives at the workspace root. The default is `max_subprocess_depth: 8`. A standalone run has depth 0. Setting `max_subprocess_depth: 0` disables child runs. FlowKit rejects a call that exceeds the limit before changing the parent. Reading a local skill through `skill.context` uses the current run. Set `instruction_report` to enable the [workspace instruction report](cli.md#workspace-instruction-report).

| Path relative to the workspace root | Contents |
| --- | --- |
| `flowkit.yaml` | Engine and CLI settings. Create this file as needed. |
| `.flowkit/state.sqlite3` | Records of installations, registrations, runs, materials, and successful requests with IDs. |
| `.flowkit/packages/<name>/<version>/` | Copies of installed package files. |
| `.flowkit/views/instances/<id>.yaml` | Human-readable registration view with a reference to its configuration. |
| `.flowkit/views/runs/<id>.yaml` | Human-readable view of a run record. |
| `.agents/skills/flowkit/` | Export of the canonical bundled `SKILL.md`, including the basic operating instructions, and its grouped `references/` for agent environments. `flowkit guide` returns the same entry point, and `flowkit guide runs`, `flowkit guide workspaces`, and `flowkit guide materials` return the bundled references. |
| `materials/<owner>/<id>/v<N>.md` | Export of revisions added with `material.add`. |

A CLI run stores its input, selected skill, checkpoint, result, and child run IDs in the workspace. Revisions protect against writes based on stale state. Use `flowkit resume RUN` to read the current assignment, instructions, contract, project text, checkpoint, and next operations in readable Markdown. FlowKit holds the run state. Use `run.get` to read the run record and current revision even after completion. For scripts, the global `--format yaml` flag requests compact context as YAML; `--full-context` requests the complete diagnostic YAML response.

An instance can keep its own planning records in `state.yaml`. The extension's layout tells `roadmap.context` where to find those records. To continue a project work item, pass its ID to `roadmap.context`. To inspect a CLI run, pass the run ID returned by `start` or `delegate` to `flowkit resume`.

## State, roadmaps, slices, and maps

In Portal, the layout assigns specific paths to the roles `active`, `map`, `discussion_plan`, and `implementation_plan`. For other instances, request `flowkit context INSTANCE` for the available project roles and files. A project without a plan can manage runs directly through the CLI, and a note collection can work without runs.

| File | Purpose and fields |
| --- | --- |
| [state.yaml](../examples/portal/state.yaml) | The `work` list holds current project work that can be resumed independently. Each record contains a local `id`, an `entry`, a `stage`, a `status`, a pinned `task`, and related revisions in `refs`. Use `waiting_for` when waiting on other work. The `step` field identifies the position in the plan. The `children` field links child IDs to their `state_file` paths. |
| [state/research-07.yaml](../examples/portal/state/research-07.yaml) | State for an individual child assignment with its own instance, stage, task, and materials. |
| [Discussion roadmap](../examples/portal/roadmaps/discussions.yaml) and [implementation roadmap](../examples/portal/roadmaps/implementation.yaml) | Ordered `items` with an `id`, a `title`, and an exact `task` reference. Optional fields are `steps`, `work` (a reference to work already started), `status`, and `result`. A step can select a `skill`. The entry skill is the default. Plan lookups follow item order. |
| [Implementation slice](../examples/portal/slices/Creation%20confirmation.yaml) | A record for an individual deliverable with `id`, `version`, `status`, an exact `task` reference, and a `result` after completion. |
| `archive/<UUID>/v<N>/<filename>.md` | An immutable revision of material published with `place`. The archive includes the first and current versions. |
| [map.yaml](../examples/portal/map.yaml) | A navigational index of `files`. Each entry has a `path` and an optional `role`. Notes have `note: {id, version, type}`. Paths are relative to the instance root. |

With `mode: resume`, FlowKit looks for current work. Use `work` to choose a specific assignment. If multiple assignments match, the response lists the options. When no work is open, `resume` selects an available item. Use `mode: next` without `work` to select the next available item. To connect an entry skill to a plan, set `bind.roadmap.from_layout` on its local connection to the role of the appropriate file. The response includes the selected step and may return the text of the exact task revision in `task_material`. See the [Portal commands](../examples/README.md#read-the-plan).

## Saving project state

The `flowkit state INSTANCE [ROLE ...]` command reads `active` and roadmap roles linked to skills through the layout. If you omit the roles, it reads `active`. Every document in `result.documents` has `role`, `path`, `digest`, and `value`.

To save changes, prepare a YAML list with one entry per document. Provide the `role`, the original digest in `expected`, and the entire updated document in `value`. For a new file, pass `expected: null`. Then run `flowkit state INSTANCE --save CHANGES.yaml`. If a digest differs, reread the documents and reconcile your changes. The store accepts the changes in a single transaction. If the CLI reports `view_errors`, run `workspace.sync` to finish updating the views. The files can briefly reflect only part of the saved changes.

The [Portal copy example](../examples/README.md#save-project-state) uses one call to add a work record with its first stage and link it to a plan item.

## Materials and versions

A material is Markdown with an ID, a type, and immutable published revisions. The CLI assigns a UUID to a new note when the draft leaves the ID unspecified. Project files reference an exact version with `{id, version}`. Read operations use `{id, revision}`. The package version in a type suffix, such as `research.report@0.4.1`, selects the ontology independently of the text version. For types with a pinned version, the Markdown filename supplies the title. To add a revision through `material.add`, keep the `id` and type and put the current version in `based_on` in the front matter. FlowKit assigns the new `revision` and `version`.

The default free-form note type is `core.note@0.1.5`. Definitions pinned to `core@0.1.1`, `core@0.1.2`, `core@0.1.3`, or `core@0.1.4` remain available. A package's ontology declares domain-specific types. Each type or relation can reference detailed Markdown instructions. Use `material.describe` to get the description before filling in the required attributes.

```bash
fk call material.describe --args '{instance: portal, type: core.note, relations: true}'
```

Relations pin the definition version and target revision. The following entry is an example for the `relations` list.

```yaml
- relation: core.based_on@0.1.5
  target: {kind: note, id: example-observation, version: 1}
```

| Core relation | What A → B means |
| --- | --- |
| [core.based_on](../flowkit/bundled/core/relations/based_on.md) | A uses B as a basis. |
| [core.part_of](../flowkit/bundled/core/relations/part_of.md) | A is a substantive part of B. |
| [core.requires](../flowkit/bundled/core/relations/requires.md) | Applying, carrying out, or understanding A requires B. |
| [core.refines](../flowkit/bundled/core/relations/refines.md) | A specifies a point in B in more detail. |
| [core.illustrates](../flowkit/bundled/core/relations/illustrates.md) | A gives an example of B. |
| [core.about](../flowkit/bundled/core/relations/about.md) | B is the main subject of A. |

Use `flowkit read INSTANCE ID@VERSION` to read a specific version from the instance's map, archive, or workspace. Use `flowkit graph INSTANCE ID@VERSION --direction incoming` to find notes that link to it. These commands also work on mapped notes in a newly registered instance.

## Placement

To publish in a domain directory, run `context INSTANCE --for place` with `--role` and `--type` as needed. The response gives you the allowed directory for the role, existing subdirectories, placement instructions, and a command template. The `--type` flag adds instructions for the selected type from the installed package. In `layout.yaml`, the destination role must have a `directory`, and the `map` role must have a `reference` to the index. The `place` command accepts a Markdown draft and defaults to `core.note@0.1.5`. To publish a domain-specific note, select an installed type with `--type` and supply fields such as `attributes` and `relations` in a YAML mapping with `--metadata FILE.yaml`. FlowKit generates the published front matter.

The `--to` path is relative to the instance root and must be inside the allowed directory. FlowKit assigns an ID and version, saves the current Markdown in the domain directory, saves an immutable copy in the archive, updates the map, and returns an exact reference. To publish a new version, put the existing `id` and current version as `based_on` in the metadata file and keep the same path and type. This also works for a note prepared directly in files if its map entry matches its front matter. If the response contains `view_errors`, resolve the reported issue and call `workspace.sync` to finish publishing.

See the [Portal walkthrough](../examples/README.md#review-and-publish-the-result) for an example.
