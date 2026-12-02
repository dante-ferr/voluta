#!/usr/bin/env bash
# Open Brave in a dedicated Voluta profile with Gallery and Prismwing already loaded.
# Branded Chromium ignores --load-extension unless its kill switch is disabled,
# and the flag only applies when a new browser process starts, so this profile
# lives in its own user-data directory instead of joining a running Brave.
set -euo pipefail
data=${XDG_DATA_HOME:-$HOME/.local/share}/voluta
profile=${VOLUTA_BRAVE_PROFILE:-$data/brave-profile}

extensions=()
for directory in "$data/gallery" "${PRISMWING_PROJECT_DIR:-$HOME/Code/projects/prismwing}/extension"; do
    [[ -f $directory/manifest.json ]] && extensions+=("$directory")
done
if ((${#extensions[@]} == 0)); then
    echo 'voluta-brave: nothing to load; run make browser first.' >&2
    exit 1
fi

# Seed the GTK theme and vertical tabs only before Brave has created the profile; once it exists
# Brave owns Preferences and rewrites it on exit.
if [[ ! -e $profile/Default/Preferences ]]; then
    mkdir -p "$profile/Default"
    printf '%s\n' '{"extensions":{"theme":{"system_theme":1}},"brave":{"darker_mode":false,"tabs":{"vertical_tabs_enabled":true}}}' > "$profile/Default/Preferences"
fi

list=$(IFS=,; echo "${extensions[*]}")
# groups.py starts the copy with Wallust tab-group colors, or stock Brave when that is unavailable.
here=$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")
launcher=("${BRAVE:-brave}")
if [[ -z ${BRAVE:-} && -f $here/groups.py ]]; then
    launcher=(python3 "$here/groups.py" run)
fi
# Feed Gallery's spectrum from system audio; the bridge is a no-op when cava is missing or it already runs.
if command -v cava > /dev/null && [[ -f $here/cava-bridge.py ]]; then
    python3 "$here/cava-bridge.py" > /dev/null 2>&1 &
fi
exec "${launcher[@]}" --user-data-dir="$profile" \
    --disable-features=DisableLoadExtensionCommandLineSwitch \
    --load-extension="$list" "$@"
