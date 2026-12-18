# Brave with Prismwing and Gallery

Status: implemented. Enable the optional `browser` feature, then finish a few
Brave UI steps that Chromium-based browsers do not allow an installer to perform
for you. Voluta does not edit Brave profile databases, install extensions into a
profile, or change launch flags.

## What Voluta configures

With `features.browser` enabled:

| Step | Result |
| --- | --- |
| Dependency install | `gsettings-desktop-schemas` and `xsettingsd` |
| Wallpaper / Wallust refresh | Shared GTK theme for Brave's toolbar and sidebar |
| Wallust Prismwing template | `~/.config/prismwing/palette.json` |
| Theme publish, when Prismwing is present | Runs Prismwing's `install.py --quiet` to register the Brave native messaging host |
| Theme publish, with Gallery | Publishes the New Tab extension under `~/.local/share/voluta/gallery` |

From the Voluta checkout:

```sh
make browser
```

That enables the feature, reconciles dependencies and Gallery publication, then
runs `make theme` (Wallust consumers, Brave GTK theme, Prismwing palette/host).
You can also select the feature during `voluta install`. Enabling it later is
supported; see [Core and optional features](../architecture/features.md).

## Manual Brave appearance

Do this once per Brave profile on each host:

1. Open `brave://settings/appearance`.
2. Set the browser theme to **GTK**. Installed browser themes override GTK.
3. In **Theme and colors**, leave Dark or Device enabled.
4. Turn off **Ultra dark theme** (labeled **Darker theme** in some releases).
   That mode replaces palette lightness and can brighten a dark custom background.

Vertical tabs are the supported layout: the sidebar shares the toolbar's
Wallust background, Gallery is sized for the narrower page beside it, and the
dedicated profile below starts with them on. Tab-group accents are Brave's fixed set of nine colors; Prismwing picks the
nearest one for each group from the Wallust palette (see below).

![Voluta Gallery in Brave with vertical tabs](../assets/brave/gallery-vertical-tabs.png)

Run `make doctor` to see which of these steps are still open. Its Brave section
reads the profile's `Preferences` file without writing to it.

## Interface font

Brave's own interface (tab strip, sidebar, address bar) takes its font family
and weight from GTK's `label` style in the shared GTK font block; it ignores GTK
for size and letter spacing. Chromium cannot load every installed family on
every host: on some, Monaspace silently falls back to Noto Sans. The block
therefore lists the base family of a style name ("Monaspace Argon Light" also
as "Monaspace Argon" plus `font-weight: 300`) and then `typography.ui.fallback`.
The light font theme sets that fallback to JetBrains Mono, so Brave shows
JetBrains Mono Light where it cannot load Monaspace. Restart Brave after a
font change. Websites keep their own fonts: Voluta does not change Brave's page
font settings (`brave://settings/fonts`).

## Prismwing (website favicons)

Prismwing is a separate project. Voluta only publishes its palette JSON and, when
the project is available, registers its native host. Default checkout path:

```text
~/Code/projects/prismwing
```

Set `PRISMWING_PROJECT_DIR` if the project lives elsewhere. Without that
checkout, Voluta still writes the palette file; favicon recoloring needs the
extension and native host from Prismwing itself.

1. Clone or place Prismwing at the path above (or your override).
2. Open `brave://extensions` and enable **Developer mode**.
3. Choose **Load unpacked** and select the `extension` subdirectory that contains
   `manifest.json`. Selecting the project root fails with a missing-manifest
   error.
4. If theme publish already ran while the project was present, the native host is
   registered. Otherwise run `python3 install.py` from the Prismwing checkout,
   then reopen Brave or reload the extension.
5. Reload existing website tabs once so inactive-tab icons pick up the palette.
6. If **Imperium Wallust Favicons** is still installed, remove it first, load
   Prismwing, then reload website tabs.

Open the extension **Details** page for its settings. Manual palettes work
without the native host on pages that allow generated data images; restrictive
pages need the helper. Prefer **Use native palette** so Wallust updates keep
driving the colors.

Prismwing also recolors tab groups, in one of two ways depending on how Brave
was started:

- **Stock Brave** (for example `/usr/bin/brave`): Brave only accepts nine group
  color names, so each group gets the one nearest in hue to a palette accent. It
  applies when a group is created or the palette changes; a manual color choice
  lasts until then.
- **Voluta's patched copy** (below): the groups use the exact palette colors.

The extension's toolbar button opens a list of groups with the exact color of
each (side panel when Brave offers it, otherwise a tab). Turn the recoloring off
in the extension's settings page.

Brave can still flash a site-provided favicon before the extension takes control.
Bookmark menus and other browser-owned favicon caches are outside extension
reach. See Prismwing's own README for palette format, limits, and tests.

## Voluta Gallery (New Tab)

Gallery is the optional framed New Tab page. With the browser feature enabled,
publication keeps `~/.local/share/voluta/gallery` ready. Load it once:

1. Open `brave://extensions` and enable **Developer mode**.
2. Choose **Load unpacked**.
3. Select `~/.local/share/voluta/gallery` (the directory that contains
   `manifest.json`).
4. Confirm Brave's New Tab ownership prompt when it appears. Only one extension
   can own New Tab; pick Gallery or keep your previous provider.
5. Keep that published path stable across updates. Unpacked identity and
   browser-stored shortcuts depend on it.
6. After Gallery code updates from a Voluta refresh, use **Reload** on the
   extensions page and open a new tab. Palette and wallpaper changes refresh
   open, visible Gallery tabs automatically.

Choose **Artwork** on the page to use the current wallpaper or a specific image.
Image choice and shortcuts are browser-local storage, not companion settings.
Disable or remove the extension in Brave if you want Brave's default New Tab
again. Disabling the Voluta `browser` feature stops publication but leaves
browser-managed Gallery data until you remove the extension or clear its site
data.

Geometry, motion, permissions, and verification limits live in
[Architectural surfaces and Gallery](surfaces.md).

## Tab-group colors and short vertical tabs (optional)

Brave compiles its nine group colors into the executable, so no setting, theme
or extension can change them. `make brave-colors` runs Brave from a patched
*copy* instead:

1. `~/.local/share/voluta/brave-colors/bin` links every file of the real install
   (`/opt/brave-bin`, found from `/usr/bin/brave`) except `brave`, which is a copy
   with six color shades replaced by palette accents: `pink`, `purple`, `cyan`,
   `orange`, `green` and `yellow`. Dark mode only; the accents are lifted to a
   legible lightness because the shade is also the group's label color. `grey`,
   `blue` and `red` stay Brave's, as their shades are used across the interface.
2. A shim at `~/.local/bin/brave` runs `brave/groups.py run`, which refreshes the
   copy when Brave updates or the wallpaper palette changes (about a second) and
   then starts it with your `brave-flags.conf` as a child process it keeps
   watching (see live recoloring below). Every launcher that runs `brave`
   from `PATH` uses it, including the app selector. `make brave-colors-off` removes
   the shim.
3. Prismwing then places groups on those six exact colors. It learns that the
   running browser is the patched one because the native host checks which
   executable started it against `~/.config/prismwing/group_slots.json`, which
   Voluta writes. A stock Brave opened any other way (for example
   `/usr/bin/brave`) gets no slots, so Prismwing falls back to the nearest of
   Brave's nine colors.

Brave updates through pacman as usual; `/opt/brave-bin` is never modified. If a
new Brave no longer contains the expected color constants, or any step fails, the
launcher starts stock Brave and sends a notification, never a half-patched one.

**Group color set.** Brave 1.101 draws group colors from a newer set of shades when
its `TabGroupColorRefresh` feature is on; the patch rewrites the older set. The launcher
therefore starts the copy with `--disable-features=TabGroupColorRefresh`, merged into any
`--disable-features` you already pass. If a Brave release no longer contains that feature
name, the launcher sends a notification on every start and the groups keep Brave's colors.

**Short vertical tab rows.** The same copy lays out vertical tabs in 26 px rows
with Brave's own 4 px gap (Brave's rows are 32 px), and removes the check that would hide the
favicon and close button on a shorter tab. `voluta/brave_tabs.py` holds the sizes
and finds each of the three places by the instructions around it. Unless every one
occurs exactly once, the copy keeps Brave's spacing, still recolors the groups and
sends a notification; expect that after some Brave updates. Pinned tab tiles keep
their size. Found by shape (registers and the layout-constant number may change between releases). Checked on `brave-bin` 1.100.62 and 1.101.63 (x86-64) in an isolated profile: rows,
favicons, the active close button, a tab group and pinned tiles. Drag and drop and
animations were not checked.

**Following the wallpaper live.** The colors live in the browser's memory, so the
launcher stays running beside Brave (as its parent) and listens on
`$XDG_RUNTIME_DIR/voluta-brave-colors.sock`. When a wallpaper refresh runs
`paint_brave_theme.py`, it first asks that launcher to rewrite the same shades in
Brave's memory (about 60 places; the file on disk is untouched) and only then
sends the theme-name signal that makes Brave rebuild its colors. The tab groups
change without restarting Brave. `python3 brave/groups.py live` does the same by
hand. The launcher must be Brave's parent because the kernel (Yama ptrace scope
1) only lets an ancestor write another process's memory.

Limits:

- Live recoloring needs the browser to have been started through the launcher. A
  Brave restarted by itself (`brave://restart`), or started before the launcher
  existed, is not supervised: its colors update at the next full quit and start.
- A patched start while another Brave is running joins that process.
- Brave's executable is about 340 MB, so the copy takes that much disk.
- The replaced shades also appear elsewhere in Brave's code, so the same colors
  may show in other parts of its interface.
- Verified on Brave 158 in an isolated profile: groups in palette colors at
  start; a palette change followed by the theme signal recolored the open strip;
  stock launch fell back to the nearest colors. `tests/test_brave_groups.py`
  covers the patching, rebuilds, fallback and live memory rewrite with a fake
  executable and a real child process.

## Voluta Brave launcher (optional)

`make brave-launcher` adds a **Voluta Brave** entry to the app selector. It opens
a separate profile (`~/.local/share/voluta/brave-profile`) with Gallery and
Prismwing already loaded, so there is no Developer-mode clicking. A new profile is
seeded with the GTK theme and vertical tabs. It is a fresh profile: no sign-ins or
sync. `--load-extension` only applies when a browser process starts, which is why
it does not reuse your running Brave. Set `VOLUTA_BRAVE_PROFILE` to move it.

## Managed policy (optional, needs sudo)

`make brave-policy` installs `/etc/brave/policies/managed/voluta.json`, which
turns off Brave Rewards, Wallet, VPN and Leo so their toolbar buttons and New Tab
widgets disappear. Brave then shows "managed by your organization", and the file
applies to every profile on the host. Remove it with
`python3 tools/setup-brave.py policy --remove`. Host policy belongs in your
companion repository; this file is only the portable default, and nothing installs
it automatically. Verify it at `brave://policy`.

## Window rules

Hyprland floats and pins Brave's Picture-in-Picture window without a border.

## Checklist after install

| Done by | Action |
| --- | --- |
| You | `make browser` (or select browser at install) |
| You | Install Brave if it is not already the browser you use |
| You | Place Prismwing at `~/Code/projects/prismwing` when you want favicons |
| Voluta | Publish GTK theme, Prismwing palette, Gallery assets, and Prismwing host when available |
| You | Set Brave theme to **GTK**; disable Ultra/Darker theme |
| You | **Load unpacked** Prismwing `extension/` |
| You | **Load unpacked** `~/.local/share/voluta/gallery` and confirm New Tab |
| You | Reload website tabs once after Prismwing loads |
| Optional | `make brave-launcher`; `make brave-policy` |
| Optional | Neutral native tab-group colors; Gallery artwork and shortcuts |

## Why these steps stay manual

Chromium and Brave do not allow a desktop installer to silently load unpacked
extensions into an existing profile, claim New Tab, or flip per-profile
appearance overrides. Voluta therefore prepares files and the native host, then
leaves the Developer-mode **Load unpacked** steps and appearance toggles to you.

Component notes next to the code:
[Brave README](../../../brave/README.md). Shared toolbar background policy:
[Shared appearance](theme.md).
