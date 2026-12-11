# Login and lock screen

Startup (SDDM) and the session lock draw the same screen: one QML card and one
animated cyber-baroque scene, shared verbatim by both hosts. The card sits on one
main display; every other display shows a baroque painting.

| Piece | Path | Role |
| --- | --- | --- |
| Card | `session-lock/card/LoginCard.qml` | Clock, avatar, password field, sessions and power (greeter only). Draws only; the host checks the password. |
| Scene | `session-lock/card/Scene.qml` | Gloria rays, HUD rings with a Latin inscription, floating angels and ornaments, rising motes. Instantiated twice by the card: `plane: "back"` behind the portal and `"front"` before it, never over the form. |
| Backdrop | `session-lock/card/Backdrop.qml` | Blurred current wallpaper, palette veil and vignette; the screen edges carry no ornament. |
| Paintings | `session-lock/card/ArtPane.qml` | Secondary displays: landscape or portrait painting by screen shape, in a gilt rule. |
| Screen choice | `session-lock/card/displays.js`, `voluta/displays.py` | Picks the main display and the greeter's rotation. |
| Greeter host | `sddm/Main.qml` | Feeds `userModel`, `sessionModel` and `sddm.login`. `sddm/card` links to the shared card. |
| Lock host | `session-lock/lock.qml` | Quickshell `WlSessionLock` + `PamContext` (the `hyprlock` PAM service when present, otherwise `login`). |
| Launcher | `hypr/scripts/LockScreen.sh` | Used by the keybind, wlogout, the session menu, hypridle and the resume hooks. |

## Displays and paintings

The main display is the one with the most pixels. To choose another:

```sh
voluta login-display              # list; * marks the main display
voluta login-display set HDMI-A-1 # this host (--scope shared for all)
voluta login-display auto         # back to the highest resolution
```

The choice is `login.main_display`; a disconnected choice falls back to
automatic. A single or mirrored display, a missing painting, or any doubt about
which screen is which keeps the card, so a prompt is always visible.

The SDDM greeter runs on X11, which renames connectors and ignores Hyprland's
rotation. The login packet therefore carries each monitor's model, serial and
transform, taken from `hyprctl` when the packet is published; the greeter matches
on those and rotates its own content. After rearranging monitors, run
`voluta theme refresh`. If a rotated display is also the main one, the greeter's
pointer still moves in the unrotated direction.

On the lock, keys typed while a painting has keyboard focus go to the password
on the main display.

The paintings are CC0, listed in
`wallust/assets/login-art/CREDITS.md`. They are graded with the same palette
tones as the scene, keeping a fifth of the original paint. Replace
`landscape.jpg` (16:9) and `portrait.jpg` (9:16) to use other works.

## Arriving

The lock begins where the exit ends, played backwards. Its first picture is the
desktop as `LockScreen.sh` photographed it (the same `grim` pictures the unlock
bloom uses), so the screen no longer cuts to black. The desktop then shrinks into
the tunnel's mouth (1.7 s, the `card/shaders/tunnel.frag` shape of the exit) until only
darkness is left, the view backs out of the portal from that darkness and the form
fades in (1.4 s); on other displays the desktop stays until a painting comes down
over it. It starts only once the compositor reports the session secure and the
wallpaper, glass and frame are decoded (the desktop picture is decoded before the first frame, so nothing blinks), takes keys throughout, and a 5 s
timer shows the prompt regardless. `LockScreen.sh` skips it
(`VOLUTA_LOCK_ENTRANCE=0`) when logind reports `PreparingForSleep`.

## Entering

An accepted password zooms the main display into the portal (0.6 s, the greeter too) while the
doorway's darkness closes over it. On the lock, the session then unlocks and
click-through `voluta-unlock` overlays, prepared underneath, play the exit from
the tunnel (1.8 s, `card/Daylight.qml`): a blurred, arched tunnel mouth grows from a
single point in the darkness, the desktop's own light areas bloom in their colors
and fade by three quarters of the exit, and each painting lifts off the top. Timers, not
animations, drive the unlock and exit. The locker lives until the reveal ends; a
lock request in that time waits for it, then locks.

The greeter plays the zoom and lifts its paintings, but cannot reveal the
desktop: it is a separate X server that SDDM closes when the session starts, and
it may cut the animation short.

### Bloom

A locked session cannot see the desktop, so `LockScreen.sh` pictures each output
with `grim` just before locking (about 35 ms each, in parallel). The pictures
stay in a mode-700 directory under `$XDG_RUNTIME_DIR` (memory) and are removed
when the locker exits. `card/Bloom.qml` keeps their highlights, blurs them and
adds that light to the live desktop. Anything that changed while locked blooms
where it was. Without a picture the opening plays with no bloom.

## Preview

`tools/preview-login.sh` builds a packet from this checkout and the current
palette in `$XDG_RUNTIME_DIR/voluta-login-preview` and opens the screen in an
ordinary window. Tab switches greeter/lock, Enter simulates a wrong password,
Space pauses motion, Ctrl+A shows the painting
(`tools/preview-login.sh art` starts there), Ctrl+L replays the lock entrance, Ctrl+U plays
the accepted-password animation,
F11 toggles fullscreen. Nothing is installed or locked.
For unattended captures, run it inside a headless nested compositor
(`WLR_BACKENDS=headless cage -- …` with `grim`), never a full-screen greeter.

## Artwork and palette

The scene art lives untinted in `wallust/assets/scene/`: `portal.png` plus named
sprites. `tools/slice_scene.py SOURCE_DIR` rebuilds them from generated sheets
(transparent PNGs), splitting each sheet by alpha connectivity.

`surfaces.publish_login_packet` writes `~/.config/wallust/assets/generated/login/`
on every palette refresh: `theme.conf` (palette tokens, frame geometry, file
names, `scene=1`), the tinted `frame.png` (portal), `glass.png` (its doorway),
`scene-*.png`, the wallpaper and an optional avatar (`~/.face.icon` or
`~/.face`). Sprites are tone-mapped from luminance: shadows to the background,
midtones to the menu accent, highlights to the foreground. Tinting is skipped
when the palette and art are unchanged. Without scene art the packet falls back
to the session-menu cherub frame.

The doorway rectangle is measured from the portal's alpha: the open foot of the
arch is closed, the hollow is flood-filled, and the form sits below the arch's
curve using the median doorway width (the plinth flares at the foot).

## Greeter installation

`voluta system-setup sddm` (sudo) copies `Main.qml` and the card files into
`/usr/share/sddm/themes/voluta`, creates `/var/lib/voluta/sddm-<uid>/` owned by
the user, and links `theme.conf` and `shared/` there. The palette watcher
mirrors the packet into that directory whenever `login/theme.conf` changes, so
later palettes reach the greeter without sudo.

Enabling the feature (`voluta feature enable sddm`) runs that setup on an
installed system. Afterwards `voluta update` runs it again, asking for sudo,
only when the theme or card files changed. If sudo fails the update still
succeeds and asks again next time. `--skip-deps` never uses sudo; it prints a
reminder when the installed theme is out of date.

It selects the theme with `/etc/sddm.conf.d/zz-voluta.conf`. SDDM reads
`/etc/sddm.conf` after the drop-ins, so a `[Theme] Current=` key there would
win; setup comments that key out (keeping `sddm.conf.pre-voluta`) and
`--disable` restores it.

## Lock safety

- `LockScreen.sh` holds a runtime flock for the locker's lifetime; `--running`
  reports it (or a stray hyprlock) for hooks.
- `lock.qml` writes `$XDG_RUNTIME_DIR/voluta-lock.ready` once the compositor
  reports the session secure. Without it within 4 s the launcher stops Quickshell
  and starts hyprlock (`--no-fade-in --grace 0`).
- If the Quickshell lock exits while `hyprctl locked` is still true, hyprlock
  takes over through `misc:allow_session_lock_restore`.
- The scene stays still until half a second after the arrival begins (`motion`),
  and uses render-thread animators only.
- `VOLUTA_LOCKER=hyprlock` skips the Quickshell lock entirely.

## Validation status

Checked: unit tests for the packet, greeter mirror, staging install and launcher
probe; the real `sddm-greeter-qt6 --test-mode` on the 2560×1440 and portrait
1080×1920 outputs; Quickshell loading `lock.qml` without locking.

For the paintings: the greeter theme on a virtual two-screen layout (choice and
rotation), and an unlocked copy of the lock in headless `cage` (key forwarding).

The entry animation was checked as a mid-zoom capture and a simulated unlock
sequence without layer-shell; the overlays have not been seen on a real desktop.

Not yet checked: paintings on real monitors at boot or in a real lock, including
the rotation direction on the portrait monitor,
a real lock with password entry, suspend/resume on `frank`
(NVIDIA) and `frank-notebook`, and the installed greeter at boot.

## Layout

The whole scene fits a circle of radius `reach` (780 frame pixels) centred on
the portal. The card scales so that circle spans 92% of the screen's shorter
side, so every angel and ornament stays clear of the edges on landscape and
portrait outputs alike. On landscape outputs the spare width stretches the
circle into an ellipse: sprite centres move outward horizontally by up to 30%
(`spread`), while sizes and the HUD rings stay put. Sprite positions in `Scene.qml` are frame coordinates;
keep each one, plus its bob/drift motion, inside `reach`. Form text in the
doorway scales by `u = max(s, 0.8)` so it stays legible when the scene shrinks.
