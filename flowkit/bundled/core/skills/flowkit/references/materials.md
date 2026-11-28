# Materials

## Find, read, and follow exact revisions

Use `flowkit call material.list --args '{instance: portal}'` to list current revisions in the workspace store. For notes supplied in an instance snapshot, read `flowkit context INSTANCE` for the project map and available roles. The map lists instance-relative paths and gives each current note's `{id, version, type}`. Plain file entries are navigation; `read` and `graph` use only published or mapped notes with matching exact front matter. A Markdown link or a custom map field does not create a graph edge. Use `context INSTANCE --source SOURCE` for an allowed ordinary file returned in context. Read a specific version from the store, map, or archive using the instance ID and exact note reference.

```bash
flowkit read portal source-note@2
flowkit graph portal source-note@2 --direction incoming --relation core.based_on
flowkit call material.get --args '{instance: portal, id: source-note, revision: 2}'
```

`graph` follows `outgoing` links by default. Choose `incoming` for dependents or `both` to explore in either direction. The `--relation` filter accepts a name or an exact versioned relation ID. Each returned edge has its own source and target revision. Read the notes at those revisions before asserting a direct relationship, especially when the graph reaches one note through several edges.

Use `ID@VERSION` in the `read` and `graph` commands, `{id, revision}` in direct read and graph arguments, and `{id, version}` in project documents. The suffix in a type or relation ID identifies the installed extension version that defines it.

## Choose a type and write links

Use `core.note` for general Markdown. For a domain note, look up the type and follow its instructions and `attributes_schema`. With `material.describe`, select exactly one of `instance`, `run`, or `extension`. Supply `relations: true` with a type lookup for the available versioned relation IDs and their definitions, or pass a relation name as `type` to read its definition individually.

```bash
flowkit call material.describe --args '{instance: portal, type: core.note, relations: true}'
flowkit call material.describe --args '{instance: portal, type: core.based_on}'
```

For each link, read the exact target and choose the relation whose direction and meaning the content supports. For example, `core.based_on` points from a note to a source that shaped it. `core.part_of` points to the whole, `core.requires` to something necessary, `core.refines` to a provision made more precise, `core.illustrates` to the idea exemplified, and `core.about` to the main subject. Observe any constraints on source and target types in the definition. Use a distinct entry for each combination of relation and exact target. In the following example, replace `CORE_VERSION` with the installed version from `material.describe`.

```yaml
relations:
  - relation: core.based_on@CORE_VERSION
    target: {kind: note, id: source-note, version: 2}
```

## Publish in an instance

Run `flowkit context INSTANCE --for place` to get allowed destination directories, role instructions, and the command template. Add `--role ROLE` to focus on one directory and `--type TYPE` to get the selected type's instructions. Placement requires a directory role and a file reference for the `map` role. `--to` takes a Markdown path relative to the recipient instance and inside an allowed directory.

```bash
flowkit context portal --for place --role research_reports --type core.note
flowkit place portal draft.md --to 'Research/Retry notes.md' --role research_reports
```

Write a nonempty Markdown draft. For a new general note, plain Markdown is enough. For a domain type or links, select the type with `--type TYPE` and pass `--metadata FILE.yaml` containing `attributes` or `relations` as needed. A draft can also carry these fields in YAML front matter. FlowKit assigns the new note's ID and version, derives its title from the destination filename, updates the instance map, and saves an immutable copy under `archive/<id>/v<N>/`.

To revise a placed note, keep the same destination and exact type. Pass its existing `id` and the version you read as `based_on` in the metadata or draft front matter. Omit `version` and `revision` from a placement draft. The map and front matter must agree before revising a note brought in with a file snapshot. On a conflict, read the current note and reconcile before retrying. Keep the exact reference returned by `place`.

## Export to workspace storage

Use `material.add` when the workflow calls for a workspace material export. Pass a Markdown file with YAML front matter and a nonempty body. Supply `type: core.note` for a general note or use the domain type and required fields from `material.describe`. Specify exactly one owner, `instance` or `run`.

```bash
flowkit call material.add --args '{instance: portal, path: draft.md}'
```

FlowKit assigns an ID when omitted and stores the revision under `materials/<owner>/<id>/v<N>.md` in the workspace. To revise an exported note, keep its ID and type in the draft and set `based_on` to the current version. FlowKit assigns the next revision. Use the returned `id` and `revision` when handing off the export.

Use `flowkit guide workspaces` for instance selection and project state, and `flowkit guide runs` for assignments and delegation.
