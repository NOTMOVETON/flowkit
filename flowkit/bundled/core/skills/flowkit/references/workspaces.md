# Workspaces and instances

Run `flowkit` from the workspace root or put `--workspace DIR` before the command. Check the CLI version with `flowkit --version`. Use `flowkit --help` and `flowkit COMMAND --help` for command options.

## Set up and select an instance

1. Use the workspace identified in the request or handoff. For a new workspace, run `flowkit init DIR`. FlowKit initializes its store and installs the bundled `core` package.
2. Run `flowkit call extension.list` in that workspace to see installed package IDs in `name@version` form. Use `flowkit install PATH` to install a snapshot from a directory that contains `extension.yaml`. If package content changes, install it under a new version.
3. Register an existing instance with `flowkit register PATH`, passing its `instance.yaml` or the containing directory. The configuration supplies the instance ID and exact installed extension version. Registration records the configuration path and subsequent calls read from it.
4. For a new instance, run `flowkit create EXTENSION ID PATH` with an exact installed package ID and a fresh directory path. FlowKit creates that directory, writes `instance.yaml`, copies any package template files, and registers the instance. Use `--project PATH` to supply a different project path to the template. By default the project path is the instance directory.

Use the instance named in the request, or run `flowkit instances` (`instance.list` with no arguments) to match the requested project to a registered instance by its ID, exact extension, and directory. Request `flowkit context INSTANCE` for project files, skills, runs, and materials. Ask which instance to use if several match the request. If given a run ID, start with `flowkit resume RUN` to read its saved context. FlowKit holds the registrations and run state; load the guidance and project context through its commands instead of browsing `.flowkit/` or opening instruction source paths.

## Read and save project state

Project work can have a local work ID and, if a skill was started, a CLI run ID. Use the work ID with `roadmap.context` and the run ID with `flowkit resume RUN` or `run.get`. The instance layout locates project documents. The `active` role defaults to `state.yaml`. It contains work records that can carry an entry skill, stage, status, pinned task, material references, and links to child state files. A roadmap's ordered `items` can link to active work and define steps for an entry skill.

```bash
flowkit state portal active discussion_plan
flowkit call roadmap.context --args '{instance: portal, entry: slate-discuss, work: discussion-07}'
flowkit call roadmap.context --args '{instance: portal, entry: slate-discuss, mode: next}'
```

`flowkit state INSTANCE` reads `active` by default. Add the roadmap roles bound to the instance's skills to read the documents together. Each result document contains `role`, `path`, `digest`, and `value`. `roadmap.context` defaults to `mode: resume`, which selects open work or returns `choices` if several records match. Use `work` to select one of them. If there is no open work for the entry, `resume` selects the first available plan item. Use `mode: next` without `work` to find the first available plan item directly. Read the selected `item`, `step`, and exact `task_material` when the response includes them.

To save a coordinated state and roadmap change, prepare a YAML list with one entry per document. Copy its `role`, set `expected` to the digest you read (or `null` for a new file), and set `value` to the entire updated document. Pass the list to `flowkit state INSTANCE --save CHANGES.yaml`. If a digest changed, reread the documents and reconcile before retrying.

## Look up operations and diagnose calls

Use `flowkit guide runs`, `flowkit guide workspaces`, or `flowkit guide materials` to load the bundled reference for the task. Commands return readable Markdown with the actual requested content, results, or errors. Use `context INSTANCE --section SECTION` for a complete context section and `--source SOURCE` for an exact permitted source ID listed in the overview. Put `--format yaml` before the command when a script needs the compact structured context, or use `--full-context` for the complete diagnostic YAML response.

Use `flowkit operations` for required and optional arguments and `flowkit schema NAME` for the `extension`, `instance`, `material`, or `run` schema. Direct calls accept a YAML mapping as `flowkit call OPERATION --args '{key: value}'` or `--args @request.yaml`. For YAML responses, read `result` on success and `error` on failure. For a write you may need to retry, supply `--request-id ID` and reuse that ID with the same operation and arguments if you lose the response. When a committed write reports `view_errors`, address the reported file issue and call `flowkit call workspace.sync` to finish updating the views.

Put `--trace` before the command to get a local `trace_id`. Use `flowkit trace ID --details` to read the saved arguments and response. For a related call, put `--trace-parent ID` before the command. FlowKit keeps its trace database outside the workspace, under `$XDG_STATE_HOME/flowkit/` or `~/.local/state/flowkit/`. An `instruction_report` Markdown path in the workspace's `flowkit.yaml` records a report after each traced operation and enables tracing automatically. Relative report paths resolve from the workspace root.

Use `flowkit guide runs` for run and delegation instructions and `flowkit guide materials` for note revisions and publication.
