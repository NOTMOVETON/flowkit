---
name: create-extension
description: Design and verify a local FlowKit extension from a user workflow, including declared instructions, data contracts, and a reproducible installation.
---

# Create a FlowKit extension

Confirm what the user wants a new executor to do, the output they can verify, the package ID and version, and the directory where you can create its files. Use the current FlowKit operation passports and the exact definitions of dependencies. A package can supply instructions, reusable schemas and templates or a work tree. Add each element when the agreed scenario needs it.

## Declare the package

1. Write `extension.yaml` with the exact ID and version, declared dependencies, and paths to the parts you use. Write a compact `layout.md` that maps the author's files. Keep common package rules, instance-specific resources, and concrete assignment values in their declared owners.
2. Place each independent skill in `skills/NAME/SKILL.md` with a `name` and a discoverable `description`. In `process.yaml`, specify its source and three views. Let header identify the selection, brief explain the actual input and return, and full give a fresh executor the necessary rules, scope, and body. Use the effective brief inside full so a `use` wrapper can replace it.
3. For an external skill, declare a `use` with the connection alias and a complete wrapper when needed. Name the values the caller must supply and the exact result it should receive. The instance binds the alias. Use a named `context:project/VIEW` to read project-specific delivery or style rules when the application requires them.
4. Add reusable JSON Schemas, types and relations to the ontology when structured checks matter. State why each custom type or relation is needed. For projects that track work, declare an instance-relative `resources.work_tree` YAML path. Describe in skill instructions how the agent opens, updates and closes an item, and which work-specific evidence or human review is expected. Validate domain materials using their declared schemas.
5. Provide an instance example with declarative resource paths and only its project-specific settings. For a child space, include `space:/ancestors` once in its full entry. Describe the starting command, required instance files, expected success and a meaningful refusal.

If the user wants a local agent catalog entry, choose it explicitly in the instance's `native_skills.entries` or use `space.native_skills` for descendants. Use a project occurrence when the full view needs project context. Use the exact package form for a standalone full view. Registration reconciles the current instance. For existing descendants, preview and sync the selected subtree. Verify that the local `SKILL.md` opens the complete effective instruction. [Local selection and synchronization](../flowkit/references/workspaces.md#choose-skills-for-a-local-agent-catalog)

## Verify the result

Install the version into a disposable workspace. Register an example project and exercise its public CLI commands, including a named view, skill brief, and full read in a fresh session. Follow the generated navigation command. For work or material changes, run the actual operation and check the returned state or exact reference with a second read. Exercise one failure that protects the user's outcome, such as a missing binding, invalid argument, stale revision, or disallowed relation target. Verify that a second configured project can reuse the same package and still gets its own project context.

Report the source directory, installed version, entry command, exact files consulted and checks that passed. Give changed package bytes a new version. [Minimal package and acceptance commands](references/minimal-package.md)
