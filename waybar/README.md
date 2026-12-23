# Decorations and top glow

Wallpaper-facing decorations (angels, ornaments, and the Voluta logo in
`../wallust/assets/patera.svg`) always use the dark Wallust ink: half-brightness
`color0` with HLS lightness capped at `0.06`, shared with the box backgrounds.
The music note icons sit inside the opaque MPRIS plate and use the muted bright
ink. `#custom-patera` shows the logo
between the status plate and the power plate. Battery and power share
`group/powerplate` so they stay one medallion-facing box when the battery
module is present, and the group keeps the left radius when it is hidden. The
plate ends that face the medallion use the same 13px outer rounding as the
ornament-facing plate ends.
`#custom-mpris` only appears while `playerctl` reports Playing or Paused; the
built-in mpris module leaves a plate up for stopped browser endpoints. When no
window is focused, `hyprland/window` keeps its plate and shows a home icon with
the machine and user names (`voluta/runtime.py` fills the empty-title rewrite).

`scripts/render-decorations.py` rasterizes these into
`../wallust/assets/generated/waybar/` and writes `wallust/angel-paths.css`.
Wallpaper changes run it through the existing Walltag/Wallust refresh hook.
Callers use `/usr/bin/python3` so Arch's `python-pillow` is available when
Homebrew or Conda put another `python3` earlier on `PATH`.
The script leaves the existing rasters in place when `glow.json`, `chrome.json`,
the Waybar palette, the source SVGs, and each monitor's wallpaper are unchanged.

## Chrome outlines

Edit `chrome.json` (then refresh decorations) to tune plate and SVG outlines:

- `outline.width_px`: border thickness for plates and SVG side contours.
- `outline.color1_mix`: how far `@color1` mixes toward `@background` for
  `@bar-outline` (0 = full accent, 1 = background).
- `outline.plates.{top,right,bottom,left}`: rectangular plate sides.
- `outline.svgs.{top,right,bottom,left}`: shape-following contours on
  wallpaper-facing artwork (angels, ornaments, patera).

`render-decorations.py` writes plate borders into the `@@chrome-outline`
block in `style.css` (it must sit after `* { border: none }`) and paints SVG
side contours into the generated PNGs.

## Top glow

`glow.qml` is a Quickshell surface on the Bottom layer of every display. It sits
above the wallpaper and below all windows and Waybar. Light falls from the top edge
like sun through chapel windows: a soft wash plus leaning beams in the Wallust
palette, fading smoothly well below the bar. The Waybar GTK helper measures the
left, center, and right module boxes and writes `wallust/glow-clusters.json` when
those rects change; the glow mask eases toward them with a wide soft feather so
empty gaps stay quieter and ornament artwork stays covered. It lifts the backdrop
so the dark artwork keeps its contrast.

The beams are painted once per palette. Animation slides and slowly brightens that
texture at `fps` frames per second, so the cost is small. It pauses on battery by
default. Cluster writes are change-detected on the helper's existing 200 ms tick,
so a static-on-battery glow does not keep rewriting. `scripts/render-decorations.py`
writes `wallust/glow-state.json` from the `heaven` section of `glow.json`, and the
QML reloads both state files on change:

- `opacity` (0 to 1): peak brightness at the top edge.
- `height_px`: how far the light reaches below the top edge.
- `fps`, `drift_px_per_s`: animation rate and beam speed.
- `full_below`, `off_above`: relative luminance (0 to 1) of the wallpaper's top
  band. The glow is full below `full_below`, fades out toward `off_above`, and is
  off above it, so light tops get no glow. `render-decorations.py` measures each
  display's wallpaper on every refresh.
- `animate`, `pause_on_battery`: set `animate` to `false` for a static glow.

`hypr/scripts/StartTopGlow.sh` starts it at login and on Refresh.

Rebuild the native helper with `make -C waybar` from the repository root. The
helper animates the workspace selection and stacks the clock time and date in
one cell, sliding the date down from the top of that cell on hover. It also
holds the window-title and workspace labels to the bar font's line box, so a
large workspace icon or an emoji in a title cannot grow the bar. Clicking
the clock toggles gsimplecal, centered and floating. `gsimplecal/gtk.css`
paints that window from the Voluta palette and gives the month grid room to
breathe. `gsimplecal/lib/libgsimplecal_center.so` (build with
`make -C gsimplecal`) recenters day digits that GtkCalendar would otherwise
pin to the top of each cell.

## Workspace window icons

`window-rewrite` in `config` maps each window to a Nerd Font glyph, which takes
the workspace label color. Unlisted apps get a generic window glyph. Terminal
windows running an agent CLI, and browser tabs on YouTube or GitHub, are matched
by title.

Waybar searches each rule case-insensitively and does not keep file order among
rules of the same kind. Anchor new rules as `class<(...)>` and add an app to one
rule only. Find a window's class with `hyprctl clients -j | jq '.[].class'`.
