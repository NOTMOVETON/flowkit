#!/bin/sh
# Start the FlowKit program for a hook or as the MCP server of this plugin.
# FLOWKIT_BIN names the program when it is not `flowkit` on PATH.
set -eu
program=${FLOWKIT_BIN:-flowkit}
if ! command -v "$program" >/dev/null 2>&1; then
    printf '%s\n' "The FlowKit program was not found: $program. Install it with scripts/install.sh or set FLOWKIT_BIN." >&2
    exit 1
fi
if [ "${1:-}" = hook ]; then
    export FLOWKIT_PLUGIN_VERSION=2.0.5
fi
exec "$program" "$@"
