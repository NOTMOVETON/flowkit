---
name: flowkit
description: Use the FlowKit CLI to read an instance, explore a note's graph, and publish requested notes and revisions.
---

# FlowKit

Start with the person's request and the existing workspace. Run `flowkit operations` to look up arguments, then use `flowkit --workspace WORKSPACE call OPERATION --args '<YAML>'`. For a longer request, pass `--args @request.yaml`.

1. Identify the instance before writing. If the choice is ambiguous, ask which instance to use. Call `instance.context` with `{instance: ID}` for the purpose, local instructions and available skills. If the caller supplied a run ID, start with `run.context` and `{run: ID}`.
2. To browse notes, call `material.list` for the instance. Choose the notes relevant to the question and read each exact version through `material.get` with `{id: ID, revision: N}`.
3. Follow links with `graph` using the note's ID and revision. To find dependents, set `direction: incoming`. To narrow the search, supply a relation, for example `{id: source-note, revision: 2, direction: incoming, relation: core.based_on}`. A path through several notes helps navigation. Assert a direct relationship only when the two notes support it. Look up individual relation definitions through `material.describe`.
4. Before publishing, call `material.describe` with the type and the instance or run. Use `core.note` for a general note. For a domain-specific note, follow the extension's type definition, required attributes and frontmatter format.
5. Prepare Markdown with YAML frontmatter and a nonempty body. Publish when the person requests or confirms the write. The filename supplies the title of a core note. A new note can use `type: core.note`; FlowKit pins the installed definition and assigns an ID and version. For a revision, preserve the ID and type, and set `based_on` to the version you read. Reads through `material.get` and `graph` use the argument `revision`.
6. Record only relationships supported by the content. Pin both the relation definition and the target version, for example `{relation: core.based_on@0.1.1, target: {kind: note, id: source-note, version: 2}}`. Read that version before citing it.
7. To publish inside a recipient instance, use `flowkit context INSTANCE --for place` and `flowkit place INSTANCE draft.md --to 'Section/Title.md'`. Use `material.add` with `{instance: ID, path: FILE}` or a run ID when the workflow calls for a workspace material export. Report the returned identifier and version. If `based_on` conflicts, read the current version and reconcile the content before retrying.

When the request requires a domain skill, select it from the instance context and load its instructions through `skill.context`. A read or graph lookup can run directly against existing materials.
