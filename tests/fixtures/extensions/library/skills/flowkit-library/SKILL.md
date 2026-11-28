---
name: flowkit-library
description: Store, revise, and retrieve source records and derived notes in a FlowKit library collection.
---

# FlowKit library

Use `flowkit operations` to discover operation inputs. Put arguments in a YAML file and call `flowkit --workspace PATH call OP --args @request.yaml`. FlowKit prints the response as YAML.

Read `instance.context` for the library instance and its instructions. Record material from an identified source as `library.source`. Put the available citation, link or file reference, and relevant content in the body. Record your interpretation or synthesis as `library.note`. Preserve known authorship and use `derived_from` links to exact revisions of any sources or notes it draws on.

Use Markdown with YAML frontmatter. For example:

```yaml
---
type: library.note
title: Interview observations about the intake queue
relations:
  - relation: derived_from
    target: source-id
    revision: 1
---
```

Every material needs `type` and `title`. Each relation must pin both the target material ID and its exact revision. Omit `relations` for sources or standalone notes. Register the file with `material.add` on the library instance. FlowKit assigns IDs to new materials and stores every revision as an immutable snapshot. To revise material, keep its `id` and set `based_on` to the current revision. FlowKit allocates the next revision and earlier snapshots remain readable by their original references.

Find materials with `material.list`. For a pinned input, pass both its `id` and `revision` to `material.get` or `graph`. Return a reference such as `{id: source-id, revision: 1}` for any material another run should consume.
