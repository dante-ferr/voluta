# Login and lock screen

Startup (SDDM) and the session lock draw the same screen: one QML card and one
animated cyber-baroque scene, shared verbatim by both hosts.

| Piece | Path | Role |
| --- | --- | --- |
| Card | `session-lock/card/LoginCard.qml` | Clock, avatar, password field, sessions and power (greeter only). Draws only; the host checks the password. |
| Scene | `session-lock/card/Scene.qml` | Gloria rays, HUD rings with a Latin inscription, floating angels and ornaments, rising motes. Instantiated twice by the card: `plane: "back"` behind the portal and `"front"` before it, never over the form. |
| Backdrop | `session-lock/card/Backdrop.qml` | Blurred current wallpaper, palette veil and vignette; the screen edges carry no ornament. |
| Greeter host | `sddm/Main.qml` | Feeds `userModel`, `sessionModel` and `sddm.login`. `sddm/card` links to the shared card. |
| Lock host | `session-lock/lock.qml` | Quickshell `WlSessionLock` + `PamContext` (the `hyprlock` PAM service when present, otherwise `login`). |
| Launcher | `hypr/scripts/LockScreen.sh` | Used by the keybind, wlogout, the session menu, hypridle and the resume hooks. |

## Preview

`tools/preview-login.sh` builds a packet from this checkout and the current
palette in `$XDG_RUNTIME_DIR/voluta-login-preview` and opens the screen in an
ordinary window. Tab switches greeter/lock, Enter simulates a wrong password,
Space pauses motion, F11 toggles fullscreen. Nothing is installed or locked.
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
- The scene stays still until one second after the lock is secure (`motion`),
  and uses render-thread animators only.
- `VOLUTA_LOCKER=hyprlock` skips the Quickshell lock entirely.

## Validation status

Checked: unit tests for the packet, greeter mirror, staging install and launcher
probe; the real `sddm-greeter-qt6 --test-mode` on the 2560×1440 and portrait
1080×1920 outputs; Quickshell loading `lock.qml` without locking.

Not yet checked: a real lock with password entry, suspend/resume on `frank`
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
