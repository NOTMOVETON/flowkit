# Restore flowkit-dev from Git

The [registered manifest](../../instance.yaml) pins code-process@0.3.4 and core@0.3.2. Current development lives in [extensions/code-process](../../extensions/code-process/README.md). Do not use current source to recreate historical versions. Set `CODE_HISTORY` to an extracted backup of the retired Git repository containing the commits below, or use the exact installed snapshots from a workspace backup. The backup is only needed to restore historical dependencies, not to create a new project.

From a fresh checkout:

```bash
code_releases=$(mktemp -d)
flowkit init .
for release in \
  09b008bb826779b2b4e71a53027b68574dc9181f \
  bdca64cea7c195f6eef140f73c139ba73fdffff0 \
  274fc7600e20cf15c3296b4e3ad4dfbbd2c4ab1e \
  f0198c8a2c1008f50440dd696a8597dba08977d6 \
  9fc3d209bf2892e0afd97198781b6803a1a2dfcd \
  9d8d9dabfc5ef0236a5abdc64dda762ef43e5feb
do
  mkdir "$code_releases/$release"
  git -C "${CODE_HISTORY:?Set CODE_HISTORY to the historical archive checkout}" archive "$release" extension |
    tar -xf - -C "$code_releases/$release"
  flowkit install "$code_releases/$release/extension"
done
flowkit install process/history/core-0.1.5
flowkit install process/history/code-process-0.1.4
flowkit register instance.yaml
```

Restore the exact revisions tracked in Git. Link targets are included automatically. The original SQLite backup retains the original locations of historical revisions and the call journal.

```bash
map_revision=$(flowkit --format yaml placement context flowkit-dev --role concepts --type core.note@0.2.0 |
  awk '$1 == "map_revision:" { print $2 }')
revisions=()
while IFS=/ read -r -d '' directory id version file; do
  if [[ $directory == archive && $version =~ ^v[1-9][0-9]*$ && $file == *.md ]]; then
    revisions+=(--include-ref "$id@${version#v}")
  fi
done < <(git ls-files -z -- archive)
flowkit material restore flowkit-dev --archive archive --map-revision "$map_revision" "${revisions[@]}"
flowkit session open flowkit-dev --context
flowkit work history flowkit-dev instruction-model-runtime
```

The tracked work tree preserves revisions, materials and migration data. Use `flowkit read flowkit-dev ID@VERSION` for restored content. Back up the database, manifest, map, state, plans and archive before changing an existing workspace. Inspect the workspace and registration digest before migration. For pre-tree projects, register the old configuration with `resources.work_tree: process/work/tree.yaml`, run `flowkit work migrate flowkit-dev`, then preview and apply the 0.2.0 to 0.3.3 upgrade with the exact manifest and plan digest. Install core@0.3.2 and code-process@0.3.4 before separately upgrading from 0.3.3 to 0.3.4.

[Project layout](../layout.md) · [Restore contract](../knowledge/contracts/technical/18-material-restore.md)
