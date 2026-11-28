## Shared material rules

Use `core.note` for a general-purpose Markdown note. Choose a domain type when its contract matches the material. Use the installed type and relation definitions to decide what fields and links to include.

Use an exact `{id, version}` reference in project documents and note links. Pin the relation definition independently with its exact `name@version`. A note relation target has the form `{kind: note, id: NOTE_ID, version: N}`.

Use `flowkit context INSTANCE --for place` to read the recipient's allowed directories and role-specific instructions. Draft a Markdown file and pass it to `flowkit place INSTANCE DRAFT --to PATH` with a path relative to the instance directory. Add `--type TYPE` for a specific type and `--metadata FILE.yaml` for fields such as `attributes` and `relations`. For a new note, FlowKit assigns its ID and version and derives the title from the filename. Placement updates the map and saves an immutable copy under `archive/<id>/v<N>/`.

To revise a placed note, prepare a new Markdown draft of the same type and pass its existing `id` and current version in `based_on` through `--metadata`. Place it at the same destination. FlowKit assigns the next version and preserves the earlier version in the archive. Use the same process for a note prepared by hand once its map entry matches its front matter.

The map is a navigational index with a `files` list. Each entry has a path relative to the instance directory, an optional role, and, for a note, `note: {id, version, type}`. When preparing a new note by hand for a project snapshot, use a stable ID, version 1 and an exact type in its front matter, and record the same fields in the map. To revise it, use placement so the previous version remains available.

Use `flowkit read INSTANCE ID@VERSION` to read an exact historical version. Use `flowkit graph INSTANCE ID@VERSION --direction both` to find sources and dependents. Use `material.describe` for detailed type and relation definitions.
