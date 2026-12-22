---
name: create-extension
description: Helps you choose the smallest change that meets a real need and, when necessary, build and verify a reusable FlowKit extension.
---

# Create a FlowKit extension

Start with one real task. Write down when it comes up, what the person or agent doing it may read and change, what result can be checked, and when to stop. First, read the applicable project rules, find relevant skills, and check the exact versions of the packages already installed. For example: “Before sharing a quotation, make sure another reader can find the passage in the specified edition. If the location is missing, do not save the result.”

## Choose the smallest change

| What you need | What to do |
| --- | --- |
| A one-off result | Create an ordinary note in an existing role. |
| A recurring task with the same contract | Use a suitable skill or describe a new one: inputs, method, result, and when to stop without a result. |
| Different rules, resource paths, connections, or settings for one project | Change the instance configuration. To present the same rules differently, use a named view, not a new process or type. |
| Shared rules, skills, or verifiable contracts for multiple projects | Build an extension. Keep project-specific decisions in each project's instance. |

Propose one option and explain why the next smaller option is insufficient. If rules, inputs, or permissions conflict, point out the conflict before editing. Suggest IDs, a version, and paths that follow the project's conventions. Ask only about things that affect the task, acceptance criteria, scope, or permissions. Installing an extension does not authorize changes to someone else's projects.

## Write clear instructions and templates

Authors MUST write instructions and templates in English. Ask the user what language the project should use for responses and new materials. For a new project template variant, set `language_question` and put `{{language}}` in a local rule that both the lead and the worker receive. Do not hide the language rule in a file only the creator can access. Do not extend it to siblings or descendants without a separate reason to do so.

Instead of saying “be careful,” identify a point where two reasonable workers might take different actions. Explain what to look for, what to do, and where their authority ends. In a library project, editions might differ: “If the quotation matches but the page numbering differs, name the edition you checked. Do not copy the page number from another edition.” Suggest how to proceed without an unavailable source and state what conclusion cannot be drawn without it.

A template should help produce a usable result, not just a completed form. For each section, identify who will read it and what decision it will help them make. Remove optional fields that would otherwise be left blank. If two sentences and a reference are enough, do not make the author fill out a table. Give one good example and a similar example that gets something wrong. Do not put illustrative decisions into the rules that apply to every project.

## Build the package and check its boundaries

1. In `extension.yaml`, set `id`, a string `version`, and exact dependency keys. Keep instances and verification data outside the package root. An installed snapshot is immutable: if shipped files change, assign a new version instead of replacing the old one.
2. Put shared rules in named views. If you need a skill, set `process` and describe the skill in `process.yaml`: `header` helps callers choose the skill, `brief` gives the caller its contract, and `full` includes the effective `brief`, the relevant project view, and the procedure. The same skill should work across instances without copying its instructions.
3. If callers need to choose among recurring practices, declare independent `processes` with `when`, `input`, `method`, `result`, `stop`, and an optional boolean `review_required`. These are rules for choosing a practice, not saved work, mandatory modes, or a sequence of steps. For example, you can check a quotation without saving a note.
4. Declare a resource only where it is needed. For an ordinary new Markdown note, use `core.note@0.3.9` from `core@0.4.0`; introduce a domain-specific type only if it needs a different verifiable contract. Writing the new type's instructions in English does not change historical materials. The meanings and exact names of the relations remain unchanged: `core.based_on@0.3.0`, `core.part_of@0.3.0`, `core.requires@0.3.0`, `core.refines@0.3.0`, `core.illustrates@0.3.0`, `core.about@0.3.0`. Link to the exact revision you used, and record human acceptance only when that revision is explicitly accepted.

Package versions and exact type and relation versions are independent. Use the package version in dependency keys and `pkg:` addresses, and the definition version in material types and relations. For example, `core@0.4.0` provides `core.note@0.3.9` and `core.illustrates@0.3.0`. Keep the exact definition ID when its contract is unchanged; give a changed contract a new exact definition ID.

A package can ship an application, a bot, rules, or types without any skills. For an application, list the exact paths to UTF-8 files inside `app/`, for example `application_files: [app/read.py]`. After installation, read the shipped text with `flowkit instructions pkg:rsvp@0.1.1 app/read.py`, substituting the actual package key. FlowKit does not install application dependencies or run the application. Document the entry point, dependencies, inputs, outputs, and permitted side effects. Keep secrets and mutable data out of the snapshot. Skills for developing a reading app belong in the app's development project, not in the library project that uses it.

## Connect a capability only where it is needed

A package can declare reusable calls to its own skills. For an external skill, add the provider to `connections` in the calling instance's manifest and add the call to `occurrences.CALLER.use`, where `CALLER` is the full skill path. Do not move that binding into the package, its project templates, or neighboring occurrences. See the [local connection example](references/local-capability.md): `flowkit instructions pkg:core@0.4.0 skills/create-extension/references/local-capability.md`.

Assemble local instructions from named parts in an explicit order. To show only the available immediate children in the full instructions, add a `render` node with `data: {skills: '$skill.children'}` and `template: 'pkg:core@0.4.0/templates/skill-children.md'`. Separate the conditions for calling the skill from the procedure the worker follows. A named `contract` view can explain the input fields and show a suitable assignment and a counterexample without loading the whole procedure. For each external call, define the required inputs, the verifiable result, and what to do if the provider is unavailable. Do not silently substitute another skill.

## Ship templates, not instances

Keep source texts and partial YAML configurations in `templates/`. Do not include ready-made instance directories, `instance.yaml`, material maps, work trees, plans, or other state. Offer variants only when initial setup requirements differ. Do not impose a practice the project did not ask for.

- Each `project_templates` entry needs a nonempty `description`, a nonempty ordered `config` list, and a `files` mapping (use `{}` if there are no files). Explain when to choose the variant. Paths in `config` are relative to the package root. Fragments are merged recursively and must not set the same value twice. Do not set top-level `id`, `extension`, `parent`, or `connections`, and do not fill in bindings for a specific client.
- In `files`, each key is a canonical destination path relative to the project. Set `source` relative to the package root and give it a nonempty `description` explaining what the file is for, when it applies, and what to fill in. Do not use reserved directories (`.git`, `.flowkit`) or overlapping paths. Do not generate a material role's template for future notes as a project file.
- To let the project choose its language, set a nonempty `language_question` alongside `description`, `config`, and `files`. Put `{{language}}` in the rule for responses and new materials in at least one generated file available in the ordinary project context. Declare the question and placeholder together. The CLI substitutes `{{language}}` and `{{project}}` only in generated text from `files`, not in paths or in YAML fragments from `config`.

With FlowKit CLI 0.9.0, install the package and read the output of `flowkit project templates EXACT`. Use the selected variant's question to ask the user if the language is not already known. The CLI does not prompt on stdin. For a variant with a language question, it refuses to write anything if no language is given. If the user chooses English, run `flowkit project create EXACT TEMPLATE ID PATH --language English`. For an older variant with neither the question nor the placeholder, use the same positional arguments without `--language`. Create the project outside the package, and preserve the generated language rule when editing project files. The generator writes only declared files and empty versions of declared resources. It does not register the project or overwrite existing files. Check the result, fill in local rules and connections, and then run `flowkit register PATH`.

## Verify before handing off

- In a clean workspace, verify installation of the exact package, the list of variants, and which files are generated. For a variant with a language question, check that the question is shown, the chosen value is substituted, and creation fails without an answer. Make sure there are no extra resources or map entries.
- Check two instances of the same installed snapshot with different local rules. Compare the entry point, applicable process, `header`, effective `brief`, and `full`: the shared contract stays the same, while the full instructions include the local rule and language.
- Give the worker one complete set of inputs and one that lacks a required input. Compare the results with the criterion you wrote in advance: for example, the quotation is separate from the conclusion, and when information is missing, the worker names it instead of guessing and saves nothing. Showing the instructions does not prove they were followed.
- If you are verifying a write, check the receipt for what was applied and the exact path and revision it names. Read the result again only to answer a specific question the receipt leaves open. Installation, execution, and human acceptance are separate confirmations.

Report the option you chose, the paths you changed, and, if applicable, the exact package key. Give the entry command and state what you checked and what remains unchecked. See the [step-by-step minimal package example](references/minimal-package.md): `flowkit instructions pkg:core@0.4.0 skills/create-extension/references/minimal-package.md`.
