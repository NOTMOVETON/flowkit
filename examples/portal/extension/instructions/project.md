# Shared Slate rules

The location of `instance.yaml` determines the project directory. The package layout defines the roles of instance documents and sections. Resolve relative `reference` and `directory` paths against the project, and layout instruction paths against the package's layout file. Work names, material names, and the system under study come from the instance.

## State and plans

Roadmaps record intent, ordering, and dependencies. `roadmap.context` reads the selected work and item by `instance` and `entry` without changing files. When several work items match, it returns `choices` for a human to select. Supply `work` to confirm the selection. With no open work, `resume` offers the first unclaimed item. `next` selects an unclaimed item regardless of current work. A step uses the entry's input by default or the connection alias explicitly provided for that step. A local connection can also use its `use` name. Invoke an external connection through `run.call` with the returned `connection`. The parent needs a separate connection to access internal skills of an external process. In `state.yaml`, record only started work. A started work item's `entry` identifies the process entry and `stage` records the actual stage. Record `step` only if the corresponding roadmap item defines steps, using one of its step identifiers.

`waiting` records the reason for waiting and the condition for resumption. `children` lists child work relevant to resumption. `refs` is a flat list of exact material references. Roles such as `brief`, `spec`, `plan`, `checks`, and `result` can be described separately in the slice. Cite the versions actually used. You can store detailed state separately when the work item explicitly references it.

Record actual events in state, including the start, completed stage, reason for returning, waiting condition, result, and decision. Record completion only once the work is complete. Update affected state and references when facts change. Preserve history and leave unrelated work active.

## Resumption and delegation

Read current state, inputs, decisions, and the reason work stopped. If an input changed, identify the discrepancy and return affected work to the appropriate stage. Independent work can continue in parallel. Finish execution on a result before assigning final acceptance of it.

Discover commands and their schemas through `flowkit operations`. Obtain a regular skill within the current run through `skill.context`. Call separate local child work through `run.call` with an explicit `skill` and exact inputs. Start external work through `run.start` with an explicit `skill`. A call establishes the runtime parent relationship independently of project fields. For an independent child with `wait: false`, save the reason for waiting and fetch the result later.

While waiting for a decision, evidence, or a fix, call `run.checkpoint`. In `note`, record the reason, exact inputs, open question, and next action. The optional `skill` identifies the continuation. Verify the child's result and limitations before resuming its parent. Decide on parent acceptance separately. `run.finish` finishes the work specified by its contract. Keep implementation open after the related discussion ends if its own work continues. Save any changes to project YAML files separately from runtime commands.

## Materials

`map.yaml` associates a file with an identifier and exact `version`. Publish substantive changes as new revisions and keep the previous versions. Record actual check outcomes separately from planned ones. Follow the material rules supplied in the FlowKit context. The package provides shared instructions and contracts. The instance's `process.yaml` and caller instructions define local connections and limits.
