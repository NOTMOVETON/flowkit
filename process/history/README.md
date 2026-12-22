# Restore flowkit-dev from Git

Use a clean checkout, FlowKit CLI 0.9.1 and the standalone code-process repository. The active pair is `code-process@0.8.0` and `core@0.4.0`. Older schemas are data in [contracts.yaml](contracts.yaml), pinned by the [manifest](../../instance.yaml), not installed extensions. They cannot authorize new publications. Keep the original workspace backup for the call journal and original locations of past revisions.

From the workspace root in Bash:

```bash
set -euo pipefail
source_dir=$(mktemp -d)
git -C ../flowkit-code archive cbc64aa extension | tar -xf - -C "$source_dir"
flowkit init .
flowkit install "$source_dir/extension"
flowkit register instance.yaml
map_revision=$(flowkit --format yaml placement context flowkit-dev --role concepts --type code-process.concept@0.7.4 |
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

Migration created one successor per placed note, retaining its ID, body and exact link targets. The old slice required both reviews; the new slice expresses those requirements explicitly. Historical candidate and assessment records remain available under their old types. Their new editions use implementation-result and review-result respectively. No new human acceptance is implied.
