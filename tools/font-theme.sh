#!/usr/bin/env bash
# Switch the shared UI font theme: "futuristic" (Oxanium) or "light" (Monaspace Argon Light).
set -euo pipefail
root=$(dirname -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")")
voluta="$root/bin/voluta"
case ${1:-} in
  futuristic)
    for key in family fallback size_pt letter_spacing_px qt_letter_spacing_px web_letter_spacing_px web_word_spacing_px; do
      "$voluta" theme reset "typography.ui.$key" >/dev/null
    done
    gtk_font='Google Sans Flex Medium 11 @opsz=11,wght=500' ;;
  light)
    "$voluta" theme set typography.ui.family '"Monaspace Argon Light"' >/dev/null
    # Chromium (Brave's interface) cannot load Monaspace on every host; JetBrains Mono Light is the nearest it can.
    "$voluta" theme set typography.ui.fallback '["JetBrains Mono", "sans-serif"]' >/dev/null
    "$voluta" theme set typography.ui.size_pt 10 >/dev/null
    "$voluta" theme set typography.ui.letter_spacing_px 0.6 >/dev/null
    "$voluta" theme set typography.ui.qt_letter_spacing_px 0.3 >/dev/null
    "$voluta" theme set typography.ui.web_letter_spacing_px -0.4 >/dev/null
    "$voluta" theme set typography.ui.web_word_spacing_px -3 >/dev/null
    gtk_font='Monaspace Argon Light 10' ;;
  *) echo "usage: ${0##*/} futuristic|light" >&2; exit 2 ;;
esac
config=${XDG_CONFIG_HOME:-$HOME/.config}
for ini in "$config/gtk-3.0/settings.ini" "$config/gtk-4.0/settings.ini"; do
  [[ -f $ini ]] && sed -i "s/^gtk-font-name.*/gtk-font-name = $gtk_font/" "$ini"
done
command -v gsettings >/dev/null && gsettings set org.gnome.desktop.interface font-name "$gtk_font" || true
"$root/tools/refresh-theme.sh"
echo "Font theme: $1 (reopen Brave, Dolphin and Discord; VS Code restarts when its UI font changes; Waybar reloads with the palette)"
