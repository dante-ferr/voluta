"""Resolve shared appearance and publish it to generated app palettes."""

import argparse
import colorsys
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from cli import config_home, hostname, resolve
from design import (
    apply_kitty_fonts,
    apply_rofi_fonts,
    bb_font_tokens,
    export_payload,
    gsimplecal_font_block,
    waybar_labels_block,
    gtk_font_block,
    replace_marked_block,
    resolve_design,
    swaync_tokens_block,
    vesktop_font_block,
    web_app_font_block,
    theme_css,
    theme_sh,
)
import vscode


def read_palette(path):
    return {key: tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
            for key, value in re.findall(r"^wc_(\w+)='([0-9a-fA-F]{6})'\s*$", path.read_text(), re.M)}


def background_policy(palette, directory=None, host=None):
    settings, _ = resolve(directory if directory is not None else config_home(), hostname(host))
    policy = settings["appearance"]["background"]
    token = policy["source"]
    key = "source_bg" if token == "background" and "source_bg" in palette else "bg" if token == "background" else token[5:]
    if key not in palette:
        raise ValueError(f"palette has no background source {token}")
    return palette[key], policy["darken"]


def preferred_background(palette, directory=None, host=None):
    source, darken = background_policy(palette, directory, host)
    return tuple(round(channel * (1 - darken)) for channel in source)


def _contrast(first, second):
    def luminance(color):
        linear = [c / 3294.6 if c <= 10 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in color]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


def selection_colors(palette, background):
    """The one definition of selected text: (highlight, text) for every app.

    The highlight is the most vivid of the palette's accent colors. Its hue and
    saturation stay; lightness moves only if the background, which doubles as
    the selected text color, would not be readable on it.
    """
    accents = [palette[str(i)] for i in (*range(1, 7), *range(9, 15)) if str(i) in palette]
    vivid = max(accents or [palette["fg"]], key=lambda color: max(color) - min(color))
    hue, lightness, saturation = colorsys.rgb_to_hls(*(c / 255 for c in vivid))
    step = 0.01 if _contrast(background, (255, 255, 255)) >= _contrast(background, (0, 0, 0)) else -0.01
    while _contrast(vivid, background) < 4.5 and 0 < lightness < 1:
        lightness = min(1, max(0, lightness + step))
        vivid = tuple(round(c * 255) for c in colorsys.hls_to_rgb(hue, lightness, saturation))
    return vivid, background


def bb_theme_file():
    return Path.home() / ".bb/theme/voluta/theme.css"


def bb_cli():
    found = shutil.which("bb")
    if found:
        return found
    local = Path.home() / ".bb/bin/bb"
    if local.is_file() and os.access(local, os.X_OK):
        return str(local)
    return None


def stamp_bb_tokens(text, design):
    for name, value in bb_font_tokens(design).items():
        text = re.sub(rf"({re.escape(name)}:\s*)[^;]+;", lambda match, value=value: match[1] + value + ";", text)
    return text


def reapply_bb_theme():
    """Reload the voluta theme into a running bb after Wallust rewrites the file.

    bb stores custom CSS on the server, so rewriting theme.css is not enough.
    Skip when bb is missing or another theme is active.
    """
    path = bb_theme_file()
    cli = bb_cli()
    if cli is None or not path.is_file():
        return False
    try:
        shown = subprocess.run([cli, "theme", "show", "--json"], capture_output=True, text=True, timeout=8)
        if shown.returncode != 0:
            return False
        active = json.loads(shown.stdout).get("themeId")
        if active != "voluta":
            return False
        applied = subprocess.run([cli, "theme", "set", "voluta"], capture_output=True, text=True, timeout=8)
        return applied.returncode == 0
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, ValueError):
        return False


def write_changed(path, text):
    if path.exists() and path.read_text() == text:
        return False
    # Generated application files may be symlinked into the deployed tree.
    destination = path.resolve() if path.is_symlink() else path
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=destination.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(text)
    try:
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return True


def _ensure_gtk_design_block(text, design, body=None):
    start, end = "/* @@voluta-design:start */", "/* @@voluta-design:end */"
    body = body or gtk_font_block(design)
    if start in text and end in text:
        return replace_marked_block(text, "voluta-design", body)
    return text.rstrip() + f"\n\n{start}\n{body}{end}\n"


# Generated files whose dark surfaces follow appearance.background. A new
# consumer only needs a {{background}} in its template and a line here.
SURFACE_FILES = (
    "gtk-3.0/gtk.css",
    "gtk-4.0/gtk.css",
    "hypr/wallust/colors-gtk.css",
    "hypr/wallust/wallust-hyprland.conf",
    "karere/custom.css",
    "kitty/kitty-themes/01-Wallust.conf",
    "limusic/matugen.css",
    "quickshell/qml_color.json",
    "rofi/wallust/colors-rofi.rasi",
    "swaync/wallust/colors-swaync.css",
    "vesktop/themes/voluta.theme.css",
    "walltag/wallust/colors-walltag.css",
    "waybar/wallust/colors-waybar.css",
    "wlogout/wallust/colors-wlogout.css",
)
# Definitions that must keep the extracted value: raw palette slots and sources.
RAW_DEFINITION = re.compile(r"\s*(?:@define-color\s+|\$)?(?:color\d+|\w*source_bg)\b")


def recolor(text, stale, color):
    """Replace stale RGB values, written as hex or as an r,g,b triplet."""
    if not stale:
        return text
    hexes = "|".join("".join(f"{c:02x}" for c in value) for value in stale)
    triplets = "|".join(",".join(map(str, value)) for value in stale)
    pattern = re.compile(rf"(?:(?<=#)|(?<=rgb\()|(?<=rgba\())(?:{hexes})|(?<![\d.])(?:{triplets})(?![\d.])", re.I)

    def replacement(match):
        return ",".join(map(str, color)) if "," in match[0] else "".join(f"{c:02x}" for c in color)

    return "".join(line if RAW_DEFINITION.match(line) else pattern.sub(replacement, line)
                   for line in text.splitlines(keepends=True))


def publish_design(config, cache, design, background=None, background_rgb=None, source_background=None):
    """Write design-token exports and apply them to stylesheet/conf consumers."""
    changed = False
    generated = cache / "voluta"
    payload = export_payload(design, background, background_rgb, source_background)
    changed = write_changed(generated / "theme.json", json.dumps(payload, indent=2) + "\n") or changed
    changed = write_changed(generated / "theme.css", theme_css(design, background)) or changed
    changed = write_changed(generated / "theme.sh", theme_sh(design, background, background_rgb)) or changed

    def edit(relative, transform):
        nonlocal changed
        path = config / relative
        if path.is_file():
            changed = write_changed(path, transform(path.read_text())) or changed

    # Marker-driven stylesheet roots. Waybar style.css stays hardcoded (no token rewrite).
    edit("swaync/style.css", lambda text: replace_marked_block(text, "voluta-tokens", swaync_tokens_block(design)))
    for marker, block in (("voluta-font", gsimplecal_font_block), ("voluta-labels", waybar_labels_block)):
        # Waybar's stylesheet is hand-owned; rewrite only the blocks it opts into.
        edit("waybar/style.css", lambda text, m=marker, b=block: (
            replace_marked_block(text, m, b(design)) if f"/* @@{m}:start */" in text else text))
    edit("gsimplecal/gtk.css", lambda text: replace_marked_block(text, "voluta-font", gsimplecal_font_block(design)))

    # Conf files that own typography keys.
    edit("kitty/kitty.conf", lambda text: apply_kitty_fonts(text, design))
    for relative in ("rofi/config.rasi", "rofi/dashboard.rasi", "rofi/picker.rasi"):
        edit(relative, lambda text: apply_rofi_fonts(text, design))

    # Global GTK user stylesheets (Wallust output + design markers).
    for relative in ("gtk-4.0/gtk.css", "gtk-3.0/gtk.css"):
        edit(relative, lambda text: _ensure_gtk_design_block(text, design))

    # Vesktop theme: Wallust rewrites the file, so re-append the shared font block.
    edit("vesktop/themes/voluta.theme.css", lambda text: _ensure_gtk_design_block(text, design, vesktop_font_block(design)))

    # Web-view apps ignore GTK fonts, so they get the same shared block.
    for relative in ("karere/custom.css", "limusic/matugen.css"):
        edit(relative, lambda text: _ensure_gtk_design_block(text, design, web_app_font_block(design)))

    # VS Code settings opt in through `make vscode`. Custom UI Style does not
    # re-apply on startup, so the publisher also rewrites the patched workbench.
    for path in vscode.settings_files(config):
        edit(path.relative_to(config), lambda text: vscode.set_font(text, vscode.font_value(design)))
    changed = vscode.sync_installs(config, vscode.font_value(design)) or changed

    # bb theme lives outside XDG_CONFIG_HOME. Wallust writes it; publish stamps tokens.
    path = bb_theme_file()
    if path.is_file():
        changed = write_changed(path, stamp_bb_tokens(path.read_text(), design)) or changed

    # Disposable per-app copies of the CSS variables sheet.
    for relative in (
        "waybar/wallust/tokens.css",
        "swaync/wallust/tokens.css",
        "hypr/wallust/tokens.css",
    ):
        path = config / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        changed = write_changed(path, theme_css(design, background)) or changed

    return changed


def publish(config=None, cache=None, directory=None, host=None):
    config = config or Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    cache = cache or Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    settings_dir = directory or config / "voluta"
    settings, _ = resolve(settings_dir, hostname(host))
    design = resolve_design(settings.get("appearance", {}))

    shell = config / "hypr/wallust/colors-shell.sh"
    palette = read_palette(shell)
    source, darken = background_policy(palette, settings_dir, host)
    background = tuple(round(channel * (1 - darken)) for channel in source)
    color = "#" + "".join(f"{channel:02x}" for channel in background)
    changed = False

    def edit(path, transform):
        nonlocal changed
        if path.is_file():
            changed = write_changed(path, transform(path.read_text())) or changed

    # Templates paint surfaces with {{background}}. Swap both that extracted value
    # and any previously published one, so a policy change needs no new palette.
    stale = {palette.get("source_bg", palette["bg"]), palette["bg"]} - {background}
    for path in (*(config / name for name in SURFACE_FILES), cache / "wallust/colors.json"):
        edit(path, lambda text: recolor(text, stale, background))
    edit(bb_theme_file(), lambda text: recolor(text, stale, background))

    def shell_colors(text):
        if "source_bg" not in palette:
            text = re.sub(r"^wc_bg=", f"wc_source_bg='{''.join(f'{c:02x}' for c in palette['bg'])}'\nwc_bg=", text, flags=re.M)
        return re.sub(r"^wc_bg='[0-9a-fA-F]{6}'", f"wc_bg='{color[1:]}'", text, flags=re.M)

    edit(config / "hypr/wallust/colors-shell.sh", shell_colors)

    highlight, highlight_text = ("#" + "".join(f"{c:02x}" for c in value)
                                 for value in selection_colors(palette, background))

    def selection(text, name, separator):
        for suffix, value in (("", highlight), (r"[-_]fg", highlight_text)):
            text = re.sub(rf"({name}{suffix}{separator})[^;\n]+;", lambda m: m[1] + value + ";", text)
        return text
    edit(config / "hypr/wallust/colors-gtk.css", lambda text: selection(text, "@define-color imperium_selection", " "))
    edit(config / "vesktop/themes/voluta.theme.css", lambda text: selection(text, "--voluta-selection", r":\s*"))

    def bb_selection(text):
        text = re.sub(r"(--primary:\s*)[^;]+;", lambda match: match[1] + highlight + ";", text)
        return re.sub(r"(--primary-foreground:\s*)[^;]+;", lambda match: match[1] + highlight_text + ";", text)

    edit(bb_theme_file(), bb_selection)

    source_hex = "#" + "".join(f"{c:02x}" for c in palette.get("source_bg", palette["bg"]))
    changed = publish_design(
        config,
        cache,
        design,
        background=color,
        background_rgb=background,
        source_background=source_hex,
    ) or changed
    reapply_bb_theme()
    from surfaces import publish as publish_surfaces
    publish_surfaces(config=config, directory=settings_dir, host=host)
    return changed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        publish()
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Voluta theme: {error}\n")
