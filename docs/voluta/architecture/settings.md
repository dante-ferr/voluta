# Settings, installation and the companion

Status: implemented. Arch Linux is supported; use a regular desktop account.
AUR dependencies require `paru` or `yay`. No remote repository is created.

## Ownership and precedence

| Layer | Location and behavior |
| --- | --- |
| Public defaults and code | Core checkout (`voluta/defaults.json`). Pull changes here, then run `voluta update`. Machine-oriented JSON stays in the public core. |
| Shared personal preferences | `${XDG_CONFIG_HOME:-~/.config}/voluta/settings.toml` (legacy `settings.json` still loads). Preserved across updates. |
| Host preferences | `voluta/hosts/<hostname>.toml` under the personal settings directory (legacy `.json` still loads). Override shared values. |
| Optional Lua hooks | Companion `shared.lua`, then `hosts/<hostname>.lua`, then `<hostname>-power.lua`. Trusted personal code. |
| Deployed application config | `${XDG_DATA_HOME:-~/.local/share}/voluta/current/`. Config links point here so app writes cannot dirty the public checkout. |
| Backups and ownership manifest | `${XDG_STATE_HOME:-~/.local/state}/voluta/`. Retained across updates/uninstall. |
| Palettes, sessions and runtime files | Local generated output/state. Never synchronize as shared preferences. |

### Format and merge path

Personal overlays use **TOML** so comments and nested tables (`appearance.*`,
`hyprland.input`, …) stay easy to edit. Public defaults remain **JSON** in
`voluta/defaults.json` so the core checkout stays a compact machine default
file; companion TOML does not need to restate it.

Resolve order in `voluta/cli.py` `resolve()`:

1. Read `voluta/defaults.json` from the core checkout.
2. Recursively merge shared personal `settings.toml` (or legacy `settings.json`).
3. Recursively merge host `hosts/<hostname>.toml` (or legacy `.json`).

When both `.toml` and `.json` exist for the same layer, **TOML wins**. Objects
merge recursively; arrays/scalars replace. `false` explicitly disables a feature
or named command. Removing an override restores inheritance from a lower layer.
Voluta TOML accepts a `null` value (JSON-compatible) for explicit unsets such as
environment clears. `voluta init`, `voluta update`, and preference writers migrate
a JSON-only layer to TOML when no sibling `.toml` exists, renaming the JSON file
to `*.json.bak` so values are not destroyed.

The `hyprland` object and declarative monitor/workspace rules apply after personal
Lua hooks. Keybinding overrides replace matching default chords; new chords are
additive. Named `startup` commands run once at login; false disables an entry.

Example shared personal overlay:

```toml
version = 1

[features]
session_restore = true

[hyprland.input]
kb_layout = "us,br"

[appearance.background]
darken = 0.5
max_lightness = 0.06
```

The compositor loader validates complete helper output rather than relying on
`pclose()` status: Hyprland may reap that child early and return ECHILD. It keeps
last-known-good preferences on a later helper failure. Tests cover this behavior;
input settings must also be checked in the live compositor after migration.

## Commands

From the checkout, prefer Make targets for common flows:

```sh
make init
make dry-run
make install
make update
make deps
make doctor
make apply
make browser
make karere
make theme
make docs-serve
```

`make browser` enables the browser feature and refreshes themes. `make karere`
enables the Karere feature and builds `packaging/karere` (the custom-css client
plus the rustc 1.94 compile fix). An existing stock `karere` package is replaced
only after that build succeeds. Home config stays. `make update` does not enable features; it installs
packages for features that are already on. `make theme` runs
`tools/refresh-theme.sh`, which prefers the deployed Wallust refresh script.

CLI forms for everything else:

```sh
voluta show
voluta feature list
voluta feature enable session_restore
voluta feature disable session_restore
voluta feature enable rgb --scope host
voluta feature reset rgb --scope host
voluta config set input.kb_layout '"us,br"'
voluta config set input.kb_variant '",abnt2"'
voluta config set input.repeat_rate 35 --scope host
voluta config reset input.repeat_rate --scope host
voluta uninstall
```

`config set/reset` edits Hyprland options. Other settings sections are editable
TOML (or legacy JSON). Global `--host <name>` and `--config-dir <path>` precede
the subcommand. `get <dotted-key>` reads any resolved setting as JSON. Writes are
serialized and atomic, prefer `.toml` for new files, preserve companion symlinks,
and reject unsupported schema versions. Invalid compositor options still need
correction; they are not silently migrated.

`init --preserve-session` records the old always-on session-restore preference.
Repeated init preserves existing files. Uninitialized legacy configurations retain
existing Dolphin/session behavior, but a fresh `init` defaults restoration off.

## Schema version 1

| Section | Purpose |
| --- | --- |
| `features` | Boolean selections: dolphin, session_restore, rgb, browser, karere, developer_shell, obs, sddm, rice_switch. |
| `hyprland` | Options passed to `hl.config`. |
| `apps` | terminal, browser and file_manager launch commands. |
| `environment` | Login-time exports; null means unset. Unsafe known GPU backends are rejected. Run update/apply to regenerate the login script. |
| `paths` | wallpapers directory and optional other_rice checkout. |
| `keybindings` | Chord → command or false; matching defaults are replaced. |
| `startup` | Name → command or false; login-only custom actions. |
| `monitors`, `workspaces` | Arrays of Lua API-compatible rule objects, replacing inherited arrays. |
| `waybar_output` | Connector name, ordered list of names, or null for the normal all-output configuration. The first connected name (per `/sys/class/drm`) carries the bar; with none connected it falls back to all outputs. A list lets one hostname pick a different screen on different hardware, such as `["DP-2", "eDP-1"]`. |
| `dolphin_rhi` | Host-specific Qt rendering workaround. |
| `rgb` | Palette accent token and explicitly selected USB/backend device records. |
| `appearance` | Shared background policy plus design tokens (typography, density, shape, glass); see [Shared appearance](../integrations/theme.md). |

Personal shell code lives in `shell/interactive.zsh` and is sourced only for an
interactive shell with developer_shell enabled. The login path only sources the
generated `voluta-login-env.sh`; it never invokes developer tooling. Compositor
client GLX policy stays in the private host Lua hook, after compositor startup.

Host idle files are `idle/<hostname>.conf`; resume hooks are
`resume/<hostname>.sh`. Local nwg-displays outputs remain local; companion
`displays/<hostname>/{monitors,workspaces}.conf` supplies a host-specific fallback.
Declarative monitor/workspace rules override both. Never put a desktop layout in
a shared fallback that affects the notebook.

When the same hostname boots on different hardware, `hypr/workspaces.lua` maps
each workspace connector that is not connected onto a connected output no rule
already names: same connector type first (`HDMI-A-1` → `HDMI-A-2`), then the
remaining outputs in name order (`DP-2` → `eDP-1`). Connected names are never
changed, and an empty `/sys/class/drm` keeps the file as written. The shared
reader is `hypr/connectors.lua`; it reads sysfs instead of querying Hyprland
during config load.

## Companion repository

The local companion created for the owner is `~/voluta-personal`, linked from
`~/.config/voluta`. It includes both host profiles, shell preferences, scoped
idle/resume/display policy and shared app/input choices. It has no remote.
Install/attach this companion on the notebook before updating its old checkout;
copying public defaults alone intentionally does not recreate private hardware policy.

For another user:

```sh
./bin/voluta --config-dir ~/voluta-personal init
./bin/voluta companion attach ~/voluta-personal
```

Attach requires `settings.toml` or legacy `settings.json` in the companion root
and refuses an existing settings directory or a different symlink. Back up and
merge deliberately first. `examples/companion/` contains an anonymous TOML
skeleton. Version personal preferences separately, without `.env`, credentials,
generated palettes, session snapshots, logs or VM images. No provider or Git
remote is needed. Public defaults stay overlayable: only keys you set in the
companion replace matching defaults; everything else inherits from
`voluta/defaults.json` on each resolve.

## Installer, updates and rollback

The installer backs up replaced config directories/symlinks, copies maintained
sources into the deployment tree, preserves generated palettes/display state,
and merges only its integration hooks into Walltag's writable preferences
(`post_command`, and `wallpaper_root` when the companion sets `paths.wallpapers`).
Explicit wallpaper-path preferences win; GUI changes survive when that path is
not explicitly overridden. Changed managed files receive backups before update.
Core defaults update from the checkout without rewriting companion preferences.

Missing selected dependencies are installed through pacman/paru/yay. Native
Waybar support builds locally. Initial Wallust colors are seeded when missing.
`make install` and `make update` include Quickshell for the selector effects and
check that its binary starts, even when a package already provides it. Broken
Quickshell installations are replaced/reinstalled and checked again; failure
stops setup. `make doctor` / `voluta doctor` prints a readable report: missing
selected packages, Wallust v4 and Quickshell health, KVM access, and advisory
status for external theme-only consumers (Limusic, Karere). A non-zero exit
means selected deps or the renderer/Wallust check failed; theme-only notes do
not. See [Integration categories](integration_categories.md).
`make deps` runs dependency setup alone without deploying configuration.
Package installation may prompt for sudo authentication and replacement of a
conflicting third-party Quickshell provider.
`--skip-deps` deploys configuration only and skips native/privileged setup; it is
intended for provisioning environments and tests, not dependency verification.
The installed `voluta` command and the Hyprland settings helper run the recorded
source checkout when that checkout is present, so commands added after the last
copy work immediately. Pull that checkout first; updates never discard
uncommitted source changes or auto-pull. `voluta update` copies the checkout
into the deployment when that checkout is newer or a deployed file is missing,
then installs packages and reloads the live session. An unchanged checkout
leaves the deployed tree and the published theme in place.
Super+R does that copy without package installation. The deploy publishes
frames once. The key filters them again only when that publish did not run.
It reloads Hyprland after the palette and frames are on disk, and it reloads
Hyprland, Waybar, SwayNC, and the top glow when their files changed. The top
glow restart does not block the rest of the key. Dolphin's full apply runs
when the Dolphin module changed; a palette change repaints the Qt theme.
A package failure still leaves the new files in place.

Feature selection is distinct from activation. A dependency/setup failure leaves
the explicit selection saved and reports that activation needs attention. Running
`apply` retries enabled-module setup. Skipped features can be enabled later.
Disabling keeps settings and shared packages; session workers and owned module
links/system drop-ins are stopped/restored where applicable. Dolphin's already
loaded library needs a normal application restart; no file transfers are killed.
Core Qt palette generation continues when advanced Dolphin customization is off.

`uninstall` restores owned links and saved original files only when still managed.
It retains preferences, deployed app state and backups, and does not remove
packages. Switching an external rice only changes symlinks and records their
previous targets; run `rice-switch` again to return before updating Voluta.

SDDM and exact-model HID access require explicit privileged setup. They do not
restart SDDM. The SDDM QML remains root-owned; a dedicated, user-writable color-only
file lets the next greeter use the newest Wallust palette without repeated sudo.
Legacy Imperium filenames/theme identifiers remain compatibility details, while
public branding and the CLI use Voluta.

## Cursor

The default is Capitaine dark (`capitaine-cursors`), size 24. The Arch package
`capitaine-cursors` supplies both variants; `capitaine-cursors-light` is the light
theme name. Override `environment.XCURSOR_THEME` and `environment.XCURSOR_SIZE`
(strings) in companion settings. Update/apply publishes GTK 3/4 cursor settings
and login exports; Hyprland reload applies the resolved cursor to the compositor.
Existing applications may need reopening. Cursor artwork uses the upstream theme's
fixed colors; it is not recolored by Wallust.

Validated on 2026-11-07: dark theme activated in the live session with
`hyprctl setcursor`, reload returned no configuration errors, and isolated
deployment checks cover companion cursor overrides and preservation of unrelated
GTK settings. Existing application cursor caches were not exhaustively checked.
