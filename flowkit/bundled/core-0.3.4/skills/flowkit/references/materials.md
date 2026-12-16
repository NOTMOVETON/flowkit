# Read, compare and save a material

Use `flowkit material find PROJECT WORD` for published notes and `flowkit material impact PROJECT PATH` for direct neighbors. Check affected prose links separately. Paths are instance-relative; an exact note reference is `ID@VERSION`. The graph preserves the edition the author used, not whatever edition is current. To search or inspect neighbors across an enclosing wiki use `--wiki` on find or impact. For a matched edition use `flowkit read PROJECT ID@VERSION --wiki` from the original project. The exact `graph` command only resolves local or imported materials. Address writes to the actual owner. A connected skill does not combine knowledge scopes.

## Plain Markdown (map format 2)

Before creating or editing a file, run `flowkit material open PROJECT PATH --session KEY`. If placement is ambiguous, select an allowed `--role` and `--type` from the alternatives. If an unknown edit is shown, show the difference to the user. Ask whether to accept, merge or leave it. Do not edit over it. Only after approval to take exactly that file, use `flowkit material save PROJECT PATH --session KEY --accept-external`. A changed comparison needs a new decision.

Otherwise edit the body in place with no system header. Save using `flowkit material save PROJECT PATH --session KEY`. A successful reply gives the exact edition and any local references to review. A second save of unchanged content creates no edition. The session remembers the basis, not who wrote the bytes. Do not edit the same path concurrently in a shared working copy. A conflict calls for comparison, not an automatic retry.

To change structured links or record explicit approval, add `--metadata-file FILE` to save. Omitted fields are left alone, except that a new edition does not inherit acceptance. Supply the entire affected field, e.g. `relations: []` clears all links. Use the supported schema of the actual type. A note remains `core.note@0.3.3` unless the project specifies another type. Do not edit the index directly.

## Published front matter (map format 1)

Use `flowkit placement context PROJECT --role ROLE --type TYPE` for rules, template and map revision. Prepare a separate Markdown draft. Keep its exact `type`, `relations` and applicable attributes. A revision needs the existing `id` and `based_on: N` from the published edition, not `version`; a new identity omits both. Run `flowkit place PROJECT DRAFT --to PATH --role ROLE --type TYPE --map-revision N --session KEY`. Do not overwrite the current file yourself. Use `material move` for placement and `material lineage` for splits or replacements. These legacy operations do not convert an index to format 2.

## Both modes

For an explicit relation use the exact definition and a typed target, e.g. `relations: [{relation: core.illustrates@0.3.0, target: {kind: note, id: ID, version: 1}}]`. `based_on` in a draft selects its own predecessor, not a `core.based_on` edge. Read the six definitions with `flowkit instructions pkg:core@0.3.4 'extension.yaml#/context/views/ontology'`. Only use `human_accepted: true` when permitted by the type and explicitly confirmed for the content being published. If the operation committed but projection is pending, preserve the returned reference, reconcile the reported files and use `flowkit workspace sync`. Do not publish again. For recovery in a clean workspace retain the map, files and immutable archive; see `flowkit operations material.restore`.
