# Materials and versions

A material's ID is stable across revisions. Use `read INSTANCE ID@VERSION` for the edition you actually received or intend to cite. Use `graph INSTANCE ID@VERSION` to examine exact edges. `--direction incoming|outgoing|both`, `--scope current|history` and `--relation EXACT_TYPE` select the graph view. A relation target may stay historical even though the current map contains a newer edition.

Published notes have a Markdown body and typed frontmatter with `id`, `version`, `type`, `relations`, and type-specific attributes when permitted. The foundational type `core.note@0.2.1` needs no attributes. Read the type and relation instructions for other kinds. Use `{kind: note, id: ID, version: N}` for an exact note target or `{kind: instance, id: PROJECT}` for a permitted project target.

| Relation | Direction |
|---|---|
| `core.based_on` | This material uses an identified source or decision. |
| `core.part_of` | This part belongs to the target whole. |
| `core.requires` | This material depends on the target to be understood, applied, or completed. |
| `core.refines` | This material makes a target statement more precise while retaining its meaning. |
| `core.illustrates` | This example demonstrates a target idea or behavior. |
| `core.about` | The target is a main subject of this material. |

Use the exact definition ID, including its version, in `relations`. Markdown links are readable navigation. Graph edges require explicit relation declarations.

## Publish into a registered role

```bash
flowkit placement context INSTANCE --role ROLE --type EXACT_TYPE
flowkit place INSTANCE draft.md --to materials/title.md --role ROLE --type EXACT_TYPE --map-revision N
flowkit read INSTANCE ID@VERSION
```

Choose the recipient and role from the assignment. Use the returned rules, template when present, and `map_revision`. The destination is instance-relative. Supply required metadata and a nonempty body. For a new revision, retain the established path, ID and type and set `based_on` to the current edition. Omit the published `version` in a draft. If the role, map revision or material version changed, read the latest context and reconcile before retrying.

## Publish a report with completion

Prepare the ordinary result and a separate publication request. Omit the reserved field from the result. FlowKit inserts the exact reference before validating the transition.

```yaml
draft: report.md                  # Reads the report from the command's working directory.
to: materials/report.md           # Selects the path under the target instance.
role: reports                     # Selects its declared publication role.
type: core.note@0.2.1             # Chooses the exact allowed type.
expected_map_revision: 3          # Protects the current material map.
result_field: report              # Receives the exact {id, version} in the result.
```

Use `work finish TARGET WORK --revision N --result-file result.yaml --publish-file publication.yaml` with the applicable state and plan selectors. Work, plan, map and material revisions commit together. When an already published report is the result, pass its exact reference using the workflow's result contract.

Use `material move INSTANCE ID@VERSION --to RELPATH --role ROLE --map-revision N` to record a new location. `material rename INSTANCE ID@VERSION --title TITLE --map-revision N` creates a titled revision. To record a split, merge or replacement, read the exact from/to editions and use `material lineage` with the appropriate `--kind`, repeated `--from` and `--to` arguments, and the reason.

Use `material restore INSTANCE --archive DIR --map-revision N` to rebuild the index from published Markdown snapshots and the current map. Each `--include-ref ID@VERSION` adds an exact historical root used by work, plans, or documentation. Restore verifies current and archived bytes and keeps the existing versions and map revision.
