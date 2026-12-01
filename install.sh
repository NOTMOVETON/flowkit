#!/usr/bin/env bash
set -euo pipefail

source_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
user_bin=${XDG_BIN_HOME:-"$HOME/.local/bin"}

if command -v uv >/dev/null 2>&1; then
    uv_bin=$(command -v uv)
elif [[ -x "$user_bin/uv" ]]; then
    uv_bin="$user_bin/uv"
else
    printf 'Устанавливаю uv для текущего пользователя.\n'
    installer=$(mktemp "${TMPDIR:-/tmp}/flowkit-install.XXXXXXXX")
    trap 'rm -f -- "$installer"' EXIT
    curl --fail --location --silent --show-error --proto '=https' \
        https://astral.sh/uv/0.11.21/install.sh --output "$installer"
    UV_INSTALL_DIR="$user_bin" UV_NO_MODIFY_PATH=1 sh "$installer"
    uv_bin="$user_bin/uv"
fi

"$uv_bin" tool install --python '>=3.10' --reinstall-package flowkit "$source_dir"
bin_dir=$("$uv_bin" tool dir --bin)
"$bin_dir/flowkit" --version

if [[ $(command -v flowkit || true) != "$bin_dir/flowkit" ]]; then
    if setup_message=$("$uv_bin" tool update-shell 2>&1); then
        printf 'Чтобы использовать flowkit, откройте новый терминал.\n'
    elif [[ $setup_message != *'configuration files are already up-to-date'* ]]; then
        printf '%s\n' "$setup_message" >&2
    fi
    printf 'Для текущего терминала выполните:\n  export PATH=%q:"$PATH"\n' "$bin_dir"
fi
