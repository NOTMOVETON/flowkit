# Materials and versions

A material's ID is stable across revisions. Use `read INSTANCE ID@VERSION` for the edition you actually received or intend to cite. Use `graph INSTANCE ID@VERSION` to examine exact edges. `--direction incoming|outgoing|both`, `--scope current|history` and `--relation EXACT_TYPE` select the graph view. A relation target may stay historical even though the current map contains a newer edition.

Published notes have a Markdown body and typed frontmatter with `id`, `version`, `type`, `relations`, and type-specific attributes when permitted. The foundational type `core.note@0.3.3` needs no attributes and allows the optional boolean `human_accepted`. Older exact types retain their original schemas. Read the type and relation instructions for other kinds. Use `{kind: note, id: ID, version: N}` for an exact note target or `{kind: instance, id: PROJECT}` for a permitted project target.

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
```

Choose the recipient and role from the assignment. Use the returned rules, template when present, and `map_revision`. The destination is instance-relative. Supply required metadata and a nonempty body. For a new revision, retain the established path, ID and type and set `based_on` to the current edition. Omit the published `version` in a draft. If the role, map revision or material version changed, read the latest context and reconcile before retrying.

## Record human acceptance of an edition

First check whether the exact type permits this field. Omit it for unsupported types. For a supporting type, use `human_accepted: false` or omit it when human acceptance has not been given. The field is optional, and the CLI does not insert a default into published bytes. Only explicit human acceptance of the presented content justifies `human_accepted: true`. Autonomous agent decisions, reviews, test results and write receipts are not human acceptance. The CLI validates the boolean and stores the caller's statement; it does not authenticate a person.

```yaml
---
type: core.note@0.3.3
human_accepted: false
relations: []
---
```

A revision does not automatically inherit acceptance. Prepare a separate draft, retaining ID, type and current `based_on`, but never copy a previous `true` into changed content without new human acceptance. A later explicit human confirmation can be recorded by publishing a new edition with the unchanged reviewed content and `true`; it does not rewrite the old edition. Quoted strings, numbers and null are not booleans.

`material rename` resets an existing flag to `false` because it creates changed content. `material move` preserves the edition and its flag. Reads, imports and restores preserve exact historical bytes, including an absent field. Historical non-boolean values admitted by independent open schemas remain unchanged and do not establish human acceptance; the boolean check applies to new publication. Existing closed types do not gain this field automatically: domain authors adopt the new envelope in new type versions, and project roles explicitly permit those types. Independent open schemas may already allow this key, but every new publication still requires a boolean value.

## Attach evidence to a work item

Publish the report using the role and type supplied by the owning project. Keep the exact reference from the reply. The publication receipt confirms that edition. Use `flowkit read OWNER ID@VERSION` when you need to inspect the content, for example to review another agent’s result. In the work update, include that reference in the `materials` list. Preserve existing references when updating the list. Record a meaningful outcome when the work is finished.

## Maintain placements and restore history

Use `material move INSTANCE ID@VERSION --to RELPATH --role ROLE --map-revision N` to record a new location. `material rename INSTANCE ID@VERSION --title TITLE --map-revision N` creates a titled revision. To record a split, merge or replacement, read the exact from/to editions and use `material lineage` with the appropriate `--kind`, repeated `--from` and `--to` arguments, and the reason.

Use `material restore INSTANCE --archive DIR --map-revision N` to rebuild the index from published Markdown snapshots and the current map. Each `--include-ref ID@VERSION` adds an exact historical root used by work, plans, or documentation. Restore verifies current and archived bytes and keeps the existing versions and map revision.
