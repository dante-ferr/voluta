# Shared appearance

Status: implemented. `appearance` in Voluta's resolved settings is the source of
truth for the rice's base background and shared design tokens (typography,
density, shape, glass). Defaults live in `voluta/defaults.json`; persistent
shared and host overrides use personal TOML (`settings.toml` /
`hosts/<hostname>.toml`) with the normal merge precedence. Core updates preserve
those overlays.

```toml
[appearance.background]
source = "color0"
darken = 0.5

[appearance.typography.ui]
family = "Oxanium"
size_pt = 11
fallback = ["sans-serif"]

[appearance.typography.mono]
family = "Monaspace Argon"
size_pt = 10
fallback = ["JetBrainsMono Nerd Font", "monospace"]

[appearance.typography.display]
family = "Cinzel"
size_pt = 11.5
weight = 700
letter_spacing_px = 0.8
fallback = [
  "JetBrainsMono Nerd Font",
  "FiraCode Nerd Font",
  "serif",
  "monospace",
]

[appearance.typography.icon]
family = "JetBrainsMono Nerd Font"

[appearance.density]
space_xs_px = 3
space_sm_px = 6
space_md_px = 12
space_lg_px = 18

[appearance.shape]
radius_sharp_px = 0
radius_sm_px = 5
radius_md_px = 6
radius_lg_px = 8
radius_xl_px = 13

[appearance.glass]
body_alpha = 102
chrome_alpha = 191
stripe_alpha = 40
```

## Wallpaper restore

Startup runs `walltag --restore --no-post-command`, then builds one palette from
the wallpapers on all active displays. Walltag keeps each display's wallpaper in
`{wallpaper_root}/.walltag/state.json` and restores them separately. This needs
Walltag 0.1.4 or newer; older releases save only one image.

## Background

`source` selects Wallust's `background` or `color0` through `color15`. `darken`
is a number from 0 to 1. The default is half-brightness `color0`: a muted tint of
the wallpaper, shared by the Waybar plates and every other dark surface. One
Python resolver performs the RGB rounding for every consumer.

A template paints a dark surface with `{{background}}`; `voluta/theme.py` swaps
in the resolved color in every file listed in `SURFACE_FILES`. A new consumer
needs its template and one line there, with no format-specific rewrite. Palette
slot definitions (`color0` to `color15`) and `*source_bg` lines keep their values.

## Design tokens

Values are centralized; each consumer still uses its own stylesheet or conf
format. `voluta/theme.py` publishes the resolved tokens after Wallust renders
and before consumers reload:

| Role | Typical consumers |
| --- | --- |
| `typography.ui` | Dolphin/Qt, global GTK user CSS, gsimplecal |
| `typography.mono` | Kitty, SwayNC, Rofi, Dolphin terminal pane |
| `typography.display` | Exported for shared use; Waybar keeps a hardcoded Cinzel stack |
| `typography.icon` | Nerd Font symbol maps and icon fallbacks |
| `density.*` | Dolphin QSS padding/spacing |
| `shape.radius_*` | Dolphin soft corners; sharp roots (Waybar plate radii stay in `style.css`) |
| `glass.*` | Dolphin body/chrome/stripe alphas (QSS + live hook) |

Edit a token, then refresh the palette (or run `make theme`):

```sh
voluta theme set typography.ui.family '"Oxanium"'
voluta theme set glass.chrome_alpha 191
voluta theme set shape.radius_md_px 6
voluta theme reset glass.body_alpha
voluta get appearance.typography
make theme
```

Wallpaper changes apply preferences automatically through the same refresh
pipeline. `wc_source_bg` retains the extracted input; `wc_bg` is the resolved
base. Repeated refreshes therefore never darken it twice. Standalone Dolphin
and Brave generators also call this resolver, including when using an older
generated shell palette without `wc_source_bg`.

## Consumers

Background consumers are Dolphin/Qt/Kvantum and its embedded terminal, Brave's
GTK toolbar and sidebar, Kitty and its tabs, Waybar, SwayNC, Rofi, wlogout, the
generated Hyprland background token, Quickshell's window background, Limusic,
and Karere. SDDM's existing optional palette bridge reads the resolved `wc_bg`.
Foregrounds and accents retain their palette values; raised surfaces are
derived from the shared base. Hyprland window outlines use dedicated
`active_border` / `inactive_border` tokens (`color1` and `color0` lifted like
Kitty and Waybar accents) so dark wallpapers cannot leave borders near-black.

Design-token consumers rewrite marked blocks or conf keys on publish:

| Consumer | How tokens apply |
| --- | --- |
| Waybar `style.css` | Not rewritten; typography and plate radii stay hardcoded. Wallust still supplies colors |
| SwayNC `style.css` | `@@voluta-tokens` root (mono) |
| gsimplecal `gtk.css` | `@@voluta-font` (ui family) |
| Kitty `kitty.conf` | `font_family` / `font_size` from mono |
| Rofi `*.rasi` | `font:` family from mono |
| GTK 3/4 `gtk.css` | Appended `@@voluta-design` ui font block |
| Dolphin paint + live hook | QSS, qt6ct fonts, glass alphas from tokens / `theme.json` |
| Walltag `colors-walltag.css` | Libadwaita tokens; `custom_css` reloads while the app is open |
| VS Code workbench, Markdown preview, and notebooks | `custom-ui-style.font.sansSerif`, patched `--cus-sans`, the webview `.github-markdown-body` rule, and the workbench JavaScript `:host-context(.linux)` stacks, once `make vscode` opted in |
| bb `theme.css` | `--font-sans`, `--font-mono`, `--font-serif`, `--font-terminal`, and `--radius` from the design tokens |

Limusic is an [external theme-only consumer](../architecture/integration_categories.md).
Karere’s CSS is always written the same way, but WhatsApp Web injection needs the
optional `karere` feature. `voluta doctor` reports each app relative to its theme
file.

VS Code takes only the ui font; its colors and editor font stay the user's.
VS Code draws its interface in `system-ui`, which its Chromium resolves to the
fontconfig sans-serif default. It ignores the GTK font, fontconfig rules for
`system-ui`, and fontconfig aliases, so the font has to be named in the
workbench CSS. The Custom UI Style extension (`subframe7536.custom-ui-style`)
patches the installed workbench from `custom-ui-style.font.sansSerif`.

Run `make vscode` once. For each `code`, `code-oss` or `codium` found, it:

1. Installs a pacman hook (`/etc/pacman.d/hooks/voluta-<package>-owner.hook`,
   sudo) and gives the user ownership of the install directory now and after
   every upgrade. Custom UI Style cannot patch a root-owned install.
2. Installs Custom UI Style when it is missing.
3. Adds `custom-ui-style.font.sansSerif` to the user `settings.json` (comments
   kept, `.voluta-backup` copy kept).

Then run **Custom UI Style: Reload** in VS Code. That first Reload writes the
font into the installed workbench CSS, into the webview HTML that Markdown
preview loads, and into the workbench JavaScript stacks that notebook cells
use. Custom UI Style does not re-apply that patch on startup, so a later
settings change alone would leave the old font after a restart. From then on
the publisher rewrites `custom-ui-style.font.sansSerif`, `--cus-sans` in the
patched CSS, the `.github-markdown-body` webview rule, and those JavaScript
stacks whenever the ui font changes (`make font-light`, `make font-futuristic`),
updates the workbench checksums, and restarts a running editor. Settings
without the key are never touched. The stack is the ui family, its base family
for a style name, and the fallbacks. Voluta does not install editors.

bb is an external theme-only consumer. Wallust writes
`~/.bb/theme/voluta/theme.css` from `wallust/templates/colors-bb.css`.
bb stores the active palette on the server, so rewriting the file is not
enough. Run `make bb` once. It deploys the checkout, refreshes the theme, and
runs `bb theme set voluta`. Later wallpaper changes rewrite the file and
reapply it while `voluta` stays the active theme. Switching bb to another
theme stops those reloads. Voluta does not install bb. Because every client
gets the same theme, all rules sit inside `@media (pointer: fine)`. Clients
whose primary pointer is a mouse or trackpad show Voluta; touch-only clients,
such as the phone app, keep bb's default look. Square corners, the
shared UI font, and the mono terminal font come from the design tokens.
The sidebar uses 90% opacity (`e6`), matching Vesktop. The main pane uses
80% (`cc`) so the large canvas stays closer to the current Vesktop window.
`--sidebar` uses that same glass. Sticky label shields stay clear so they
do not paint opaque bands. In narrow windows, bb turns the sidebar into a
drawer fixed under the chat pane and keeps it mounted while closed. The theme
hides the closed drawer after its slide-back so it does not show through the
glass. Secondary text uses the Vesktop
mixes: muted 92% ink and faint 78% ink. A viewport-sized mask on the
message column keeps chat text solid until it nears the prompt, then fades
that text as it passes under the composer toward the status row. The mask
stays on that column at every scroll position. bb marks the column with
`data-scroll-attached` only while the timeline is at the bottom, so the
theme selects the column beside the footer. The composer and status row
stay unmasked.
Cards, the composer, menus, and
dialogs stay opaque. `--canvas`
stays opaque because bb derives those solid surfaces from it. `make bb`
also writes `~/.local/share/applications/bb-desktop.desktop` so the launcher
starts `bb-desktop --transparent-window`. Restart bb after that change;
without the flag the Linux window stays opaque. Hyprland blurs the
translucent pixels like any other glass surface.
Waybar maps the `bb-desktop` window class to the infinity glyph in the
workspace window icons.

bb appends `~/.bb/AGENTS.md` to the system prompt of every bb thread, for
all providers. When `~/.bb` exists, `voluta install` and `voluta update` link
that file to the deployed `bb/AGENTS.md`, backing up any earlier file, and
`voluta uninstall` restores it. The file tells agents that bb chat renders
math only with dollar delimiters (`$$…$$`); bb shows `\(…\)` and `\[…\]`
as plain text. New threads read it when their provider session starts.

Vesktop is also an external theme-only consumer. Wallust writes
`~/.config/vesktop/themes/voluta.theme.css` from `wallust/templates/colors-vesktop.css`,
and Vencord reloads it on every change. Wallust renders from the deployed tree,
so a new template needs a deployment first. Close Vesktop, then run
`make vesktop`. It runs `voluta update`, refreshes the theme, and sets
`enabledThemes` and `transparent` in `~/.config/vesktop/settings/settings.json`
(a `.voluta-backup` copy is kept). Vesktop has no Linux toggle for
transparency, and it rewrites that file on exit, so the target refuses to edit
it while Vesktop runs. Start Vesktop afterward. The sidebar uses 90% opacity (`e6`) and the chat body 50% (`80`).
Cards, inputs, menus, and modals stay opaque.
Corners are square. Avatars, status dots, count badges, radios and spinners stay
round, and server icons lose their SVG mask.
The publisher replaces the extracted background with the resolved base.
Discord renames its CSS variables and classes often, so the template sets both
the old and new variable names and matches classes by prefix.

Limusic reads `~/.config/limusic/matugen.css` while **Matugen** (named **Wallpaper
palette** in newer builds) is on under Settings, Appearance. Wallust writes that
file from `wallust/templates/colors-limusic.css` on every palette refresh, and
Limusic applies the new file without a restart. The publisher then replaces the
extracted background in that file with the resolved base. The window and sidebar
use that base at 65% opacity, so the wallpaper shows through. Now playing covers
the current page. The palette hides that page and leaves the song layer clear,
so the wallpaper shows through the song. Theater mode keeps the fill and hides
the window under it. A music video still punches a hole through both. Cards and
text on buttons stay opaque. The accent and foreground stay on the Wallust
palette, lifted the same way as Waybar and Kitty.

Karere needs `karere-custom-css` to read `~/.config/karere/custom.css` and inject
it into WhatsApp Web. `make karere` enables that feature. If stock `karere` is
already installed, the installer removes that conflicting package first and
keeps files in your home directory. Wallust writes the file
from `wallust/templates/colors-karere.css` on every palette refresh. The package
reloads the file while Karere is open. The chat list, conversation canvas,
and app wash use the base at 38% (chat panel, `61`) and 80% (chat list, `cc`) opacity, so the desktop
shows through; Hyprland blurs it like any translucent surface. Bubbles, the
composer, headers, menus, icons, and text stay opaque. Upstream Karere does not
load this file (it avoids WhatsApp Web injection).

Translucency also needs a small source patch,
`packaging/karere/translucent-web-view.patch`, applied by `make karere`. Karere
draws CEF's frames in a `GtkGLArea`, which drops alpha unless `has_alpha` is set
and clears to opaque black. The patch enables alpha, clears to transparent, and
tags the window with a `karere` class so the GTK sheet can clear that window's
fill without touching other apps. A stock or older `karere-custom-css` build
still works but draws the 65% layers over black.

Blur behind Karere is requested by the GTK sheet, not by Hyprland. GTK creates
the compositor's `ext_background_effect` object for every window but sends no
blur region unless the CSS asks for a `backdrop-filter`, so Hyprland blurred
nothing behind the window. `window.karere` therefore sets
`backdrop-filter: blur(24px)`, which makes GTK send the region; the strength is
still Hyprland's global `decoration.blur` (Hyprland has no per-window blur
size), so only Karere gains blur and other apps are unchanged.

Wallust also writes `wallust/templates/colors-karere-gtk.css` to
`~/.config/gtk-4.0/gtk.css` and `~/.config/gtk-3.0/gtk.css`. That sheet is the
global GTK user stylesheet: flat header bars, menus, preferences, and controls
use the shared background, ink, and accent. GTK loads it for every app on top
of the active theme. The publisher then stamps the shared UI font. Karere
reloads the GTK4 path while it is open. Text and controls stay opaque. Brave's
published Imperium GTK theme stays separate for Chromium chrome. The user
sheet skips `.chromium` on header bars, titles, entries, text views, and flat
buttons, so a theme reload can recolor Brave's tab titles and location bar.
Brave's **Ultra dark theme / Darker theme** override must be off for the GTK
background lightness to match; ordinary Dark mode can remain enabled.
Existing transparency settings remain application-specific, so wallpaper behind
translucent windows can still change their apparent color.

For additional consumers, generated exports are available at
`${XDG_CACHE_HOME:-~/.cache}/voluta/theme.json`, `theme.css` and `theme.sh`.
The JSON provides `background`, `background_rgb`, `source_background`, and the
full design-token tree; the stylesheet defines `voluta_background` plus CSS
custom properties (`--voluta-font-ui`, `--voluta-radius-md`, and related);
the shell file defines `voluta_bg`, `voluta_bg_rgb`, and matching
`voluta_font_*` / `voluta_radius_*` / `voluta_glass_*` variables. These are
disposable outputs, not preference files.

Checks: `python3 -m unittest discover -s tests -p 'test_theme.py'`,
`python3 tools/check-brave-theme.py`, `python3 tools/check-dolphin-theme.py`, and
`python3 tools/check-wallust.py`. These cover shared RGB, design tokens, host
precedence, idempotence, preserved accents/alpha, invalid overrides and existing
generators.

## Web-view apps and the UI font

Karere (WhatsApp Web) and Limusic (YouTube Music) render web pages, so they
ignore `gtk-font-name`. `publish_design` appends `web_app_font_block` (the shared
`typography.ui` family and `web_letter_spacing_px`) to `karere/custom.css` and
`limusic/matugen.css` after every Wallust refresh. Icon fonts, code, and SVG are
excluded. Reopen Limusic; Karere reloads its custom CSS live.
