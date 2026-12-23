#!/bin/sh
# Install the native Codex plugin into the profile selected by HOME and CODEX_HOME.
set -eu

if [ "$#" -ne 0 ]; then
    printf '%s\n' 'Usage: scripts/install-codex.sh' >&2
    exit 2
fi
command -v uv >/dev/null || { echo "Install uv before staging FlowKit." >&2; exit 1; }
command -v codex >/dev/null || { echo "Install Codex before adding the plugin." >&2; exit 1; }

repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
case "${XDG_DATA_HOME:-}" in
    /*) data=$XDG_DATA_HOME ;;
    *) data=$HOME/.local/share ;;
esac
base=$data/flowkit/marketplaces
marketplace=$base/flowkit-local
uv run --project "$repo" --locked --isolated --no-dev flowkit-codex stage --refresh "$marketplace"
# Avoid selecting a same-named source catalog in the checkout.
cd "$base"
codex plugin marketplace add "$marketplace"
codex plugin add flowkit@flowkit-local
printf '%s\n' \
    'Restart Codex and review the FlowKit hooks with /hooks.' \
    'Run this command from the FlowKit checkout for each trusted project.' \
    '  uv run --locked flowkit-codex activate /absolute/path/to/project'
