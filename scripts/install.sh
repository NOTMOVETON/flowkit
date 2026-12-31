#!/bin/sh
# Install the flowkit program for the current user and print how to add the agent plugins.
set -eu

repository=https://github.com/NOTMOVETON/flowkit.git

usage() {
    cat <<'TEXT'
Usage: install.sh [--git [REF]] [--semantic] [--force]

Install the flowkit program for the current user with uv, then print the commands that add
the FlowKit plugin to Codex and to Claude Code. Those commands are not run for you.

  --git [REF]  Install from the git repository instead of this checkout, at a branch or tag.
               This is the default when the script does not lie in a checkout.
  --semantic   Also install the packages for search by meaning on this computer. The command that
               downloads its model is printed and not run.
  --force      Replace a flowkit program that is already installed.
  -h, --help   Show this text.
TEXT
}

fail() {
    printf 'install.sh: %s\n' "$1" >&2
    exit 1
}

from_git=
ref=
force=
semantic=
while [ "$#" -gt 0 ]; do
    case $1 in
        --git)
            from_git=1
            case ${2:-} in
                '' | -*) ;;
                *) ref=$2; shift ;;
            esac
            ;;
        --semantic) semantic=1 ;;
        --force) force=1 ;;
        -h | --help) usage; exit 0 ;;
        *) usage >&2; exit 2 ;;
    esac
    shift
done

checkout=$(CDPATH='' cd -- "$(dirname -- "$0")/.." 2>/dev/null && pwd -P) || checkout=
if [ -z "$from_git" ] && [ -f "$checkout/pyproject.toml" ] && [ -d "$checkout/plugins/claude" ]; then
    package=$checkout${semantic:+[semantic]}
    marketplace=$checkout
else
    package="git+$repository${ref:+@$ref}"
    [ -z "$semantic" ] || package="flowkit[semantic] @ $package"
    marketplace=$repository
fi

command -v uv >/dev/null 2>&1 || fail 'uv is required. See https://docs.astral.sh/uv/getting-started/installation/'
bin=$(uv tool dir --bin)
if [ -z "$force" ]; then
    for existing in "$bin/flowkit" "$(command -v flowkit || true)"; do
        if [ -n "$existing" ] && [ -e "$existing" ]; then
            fail "$existing is already installed. Repeat with --force to replace the installation made by uv."
        fi
    done
    uv tool install --python '>=3.10' "$package"
else
    uv tool install --python '>=3.10' --force --reinstall-package flowkit "$package"
fi

program=$bin/flowkit
if ! "$program" help hook >/dev/null 2>&1; then
    printf '%s\n' "Warning: $program does not have the commands the plugins need. It is the FlowKit of the previous" \
        'generation. Set FLOWKIT_BIN to a program that runs the new one before you use the plugins.' >&2
fi
if [ "$(command -v flowkit || true)" != "$program" ]; then
    printf '%s\n' "$bin is not on PATH, or another flowkit comes first. Run: uv tool update-shell" >&2
fi

cat <<TEXT

FlowKit is installed: $program

Add the plugin to Codex, then start Codex again and review the hooks with /hooks:
  codex plugin marketplace add '$marketplace'
  codex plugin add flowkit-v2@flowkit-local

Add the plugin to Claude Code, then start a new session:
  claude plugin marketplace add '$marketplace'
  claude plugin install flowkit@flowkit

Approve a project you trust, in its folder:
  flowkit allow        for a project that already has flowkit.yaml
  flowkit init         to create one
TEXT

if [ -n "$semantic" ]; then
    cat <<'TEXT'

Download the model for search by meaning:
  flowkit fetch-model
TEXT
fi
