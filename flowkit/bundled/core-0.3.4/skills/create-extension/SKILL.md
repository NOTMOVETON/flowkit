---
name: create-extension
description: Choose the smallest FlowKit change for a workflow, then author and verify a reusable extension when one is needed.
---

# Create a FlowKit extension

Start with one real task: when does it arise, what can the executor read, and what observable result would let someone check the outcome? Inspect the current project's rules, skills and installed packages before proposing anything new.

- **New material:** use an ordinary note or an existing material role for a one-off result.
- **New skill:** write a focused instruction when the same action recurs and needs a reliable input, method and result. Reuse an existing skill if it already fits.
- **Instance change:** keep local rules, resource paths, connections and process settings in the project. If only style or presentation varies, use a named context view rather than a new process or data type.
- **Extension:** package the common rules, skills or contracts when several projects need the same practice without copying it. Keep project-specific choices out of the package.

Recommend one form, explain why the next-smaller form is insufficient, and surface conflicts in rules, inputs or authority. Infer a conventional ID, version, path and other mechanical fields from the project; show your choice instead of asking the user to fill them in. Ask only when the answer changes the task, acceptance, scope or permission. Do not install into other projects by default.

## Author and check

- Pin the package and dependencies in `extension.yaml`. Use named views for rules and `process.yaml` for reusable skills. Make `header` useful for selection, `brief` a contract for the caller, and `full` a runnable instruction with the effective brief and any needed project view. Give external calls explicit inputs, a checkable result and behavior when the dependency is unavailable; never silently substitute another skill.
- When the agent needs to choose among recurring practices, declare independent `processes` with `when`, `input`, `method`, `result`, `stop` and optional Boolean `review_required`. These are decision rules, not saved work or a mandatory sequence. Add tracked state only when the task needs it, and a new material type only when the validated contract differs from an existing type.
- Verify the same installed bytes in two local instances with different settings. Check the entry, selected profile, effective brief and full instructions, one concrete result, and a refusal that matters. Inspect write receipts for the applied change and exact references; read again only for a specific check the receipt cannot answer. Keep installation, successful execution and human acceptance distinct.

Return the chosen form, changed paths and exact package version if applicable, the entry command, and what passed or remains untested. Read the [minimal package and acceptance walkthrough](references/minimal-package.md) with `flowkit instructions pkg:core@0.3.4 skills/create-extension/references/minimal-package.md`.
