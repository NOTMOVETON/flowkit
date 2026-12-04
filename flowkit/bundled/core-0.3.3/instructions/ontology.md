# Use the common ontology

A project instance owns its live map and policy. A note ID identifies a material through revisions and paths. An exact note reference pins the content and relations of one edition. A graph target of kind `instance` identifies a project; to pin specific terms, cite the exact note edition containing them.

Use `core.note@0.3.3` for new general Markdown when the role allows it. It supports the optional boolean `human_accepted`. Only explicit human acceptance of the presented content justifies `true`; agent decisions do not. Absence and `false` do not establish human acceptance. Read the [material guide](../skills/flowkit/references/materials.md) before publishing or revising.

Older exact types retain their original schemas. Selecting this core release does not add fields to old notes or silently change their types. A domain package can adopt `pkg:core@0.3.3/ontology/definitions.yaml#/schemas/material_envelope` in a new exact type definition. Keep all required domain properties and retain historical providers.

The six directed core relations retain their `@0.3.0` definitions. Use their meaning, direction and the actual edition of each endpoint, rather than treating Markdown navigation links as graph edges.
