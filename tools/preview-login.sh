#!/bin/sh
# Open the shared login/lock screen in an ordinary window, built from this
# checkout and the current Wallust palette. Nothing is installed or locked.
# Re-run after editing session-lock/card/*.qml or the scene artwork.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
config=${XDG_CONFIG_HOME:-$HOME/.config}
runtime=${XDG_RUNTIME_DIR:-/tmp}
assets="$runtime/voluta-login-preview"
mkdir -p "$assets"
generated="$config/wallust/assets/generated"
for name in session-frame.png session-glass.png session-content.json; do
    [ -f "$generated/$name" ] && cp "$generated/$name" "$assets/"
done
# Arch python-pillow; Homebrew/Conda python3 on PATH often lacks PIL.
PYTHONPATH="$root/voluta" /usr/bin/python3 - "$root" "$config" "$assets" <<'PY'
import sys
from pathlib import Path
root, config, assets = map(Path, sys.argv[1:])
import surfaces
from theme import preferred_background, read_palette
palette = read_palette(config / 'hypr/wallust/colors-shell.sh')
palette['bg'] = preferred_background(palette, config / 'voluta')
surfaces.publish_login_packet(assets, palette, surfaces.current_wallpaper(config), root)
PY
qml=$(command -v qml6 || command -v qml || echo /usr/lib/qt6/bin/qml)
QML_XHR_ALLOW_FILE_READ=1 exec "$qml" "$root/tools/preview_login.qml" -- "$@" "$assets/login"
