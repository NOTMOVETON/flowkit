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

An extension can ship an application, a bot, rules or data types without any skills. To include application source declare exact UTF-8 paths, e.g. `application_files: [app/read.py]` in `extension.yaml`. Verify the installed text with `instructions pkg:rsvp@0.1.0 app/read.py` using the real package key. FlowKit does not install dependencies or run the application. Explain its entry point, inputs, outputs, dependencies and allowed side effects. Keep credentials and mutable data outside the installed package. The project that builds a reader uses development skills; a library using the reader does not inherit them.

## Add a capability only where it belongs

An extension can ship reusable calls to its own skills. Bind external skills only in the calling customer's `instance.yaml`: add the provider under `connections` and the call under `occurrences.CALLER.use`, where `CALLER` is the complete skill path. Do not put that binding in the package, its project templates, or sibling occurrences. Read the [assembly example](references/local-capability.md) with `flowkit instructions pkg:core@0.3.6 skills/create-extension/references/local-capability.md`. Use ordered, named sections for local guidance. To list only available direct children in the full instruction, include a `render` node with `data: {skills: '$skill.children'}` and `template: 'pkg:core@0.3.6/templates/skill-children.md'`. Explain the decision to call a skill separately from how to execute it. A named view such as `contract` can show what each input means, a sample assignment and a counterexample without loading the executor's procedure.

## Author project templates, not projects

Ship reusable sources and partial YAML under `templates/`, not ready-made instance directories, `instance.yaml`, maps, work trees, roadmaps or other project state. Keep runnable examples and their local configurations outside the package root. Offer variants only for distinct setup needs; do not make a project choose a mode or enable practices it did not request.

Each `project_templates` entry has a nonempty `description`, a nonempty ordered `config` list of package-relative YAML fragments, and `files` (use `{}` if none). Say what the variant is for and when to choose it. Fragments merge recursively without setting any value twice. Omit top-level `id`, `extension`, `parent` and `connections`; do not prefill customer-specific occurrences. In `files` use each project-relative destination as the key, with a package-relative `source` and nonempty `description`: explain what the file is for, when it applies and how to fill or adapt it. Use canonical relative paths without reserved directories or overlapping destinations. The CLI substitutes literal `{{project}}` in text files. A material role's template, used for a later note, is not a project file to generate.

Use FlowKit 0.7.0: install the package, inspect `flowkit project templates EXACT`, and run `flowkit project create EXACT TEMPLATE ID PATH` outside the package. Only declared `resources` paths get empty maps, trees or plans; don't ship seed state for them. Review what's generated, clarify project-specific choices and finish with `flowkit register PATH`.

## Author and check

- Pin the package and dependencies in `extension.yaml`. Use named views for rules and `process.yaml` for reusable skills. Make `header` useful for selection, `brief` a contract for the caller, and `full` a runnable instruction with the effective brief and any needed project view. Give external calls explicit inputs, a checkable result and behavior when the dependency is unavailable; never silently substitute another skill.
- When the agent needs to choose among recurring practices, declare independent `processes` with `when`, `input`, `method`, `result`, `stop` and optional Boolean `review_required`. These are independent decision rules, not saved work, mandatory modes or a sequence. Declare resource paths only where the setup needs them, and add a material type only when the validated contract differs from an existing type.
- Check a template in a clean workspace: only declared author files and empty resources should appear. Verify the same installed bytes in two local instances with different settings when testing a configurable skill. Check the entry, applicable process, effective brief and full instructions, one concrete result, and a refusal that matters. Inspect write receipts for the applied change and exact references; read again only for a specific check the receipt cannot answer. Keep installation, successful execution and human acceptance distinct.

Return the chosen form, changed paths and exact package version if applicable, the entry command, and what passed or remains untested. Read the [minimal package and acceptance walkthrough](references/minimal-package.md) with `flowkit instructions pkg:core@0.3.6 skills/create-extension/references/minimal-package.md`.
