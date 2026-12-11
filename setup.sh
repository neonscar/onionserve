#!/usr/bin/env bash
set -euo pipefail

source_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
app_dir="$HOME/.local/share/onionserve"
bin_link="$HOME/.local/bin/onionserve"
state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/onionserve"


install_app() {
    rm -rf "$app_dir"
    mkdir -p "$app_dir/onionserve" "$HOME/.local/bin"
    cp "$source_dir/main.py" "$app_dir/"
    cp "$source_dir"/onionserve/*.py "$app_dir/onionserve/"
    chmod +x "$app_dir/main.py"
    ln -sfn "$app_dir/main.py" "$bin_link"
    echo "Installed. tor required: sudo apt install tor"
}


uninstall_app() {
    PYTHONDONTWRITEBYTECODE=1 python3 "$source_dir/main.py" stop
    if [[ "$(readlink "$bin_link" || true)" == "$app_dir/main.py" ]]; then
        rm "$bin_link"
    fi
    rm -rf "$app_dir" "$state_dir"
    echo "Uninstalled."
}


case "${1:-}" in
    install) install_app ;;
    uninstall) uninstall_app ;;
    *)
        echo "Usage: $0 install|uninstall" >&2
        exit 1
        ;;
esac
