---@module 'hl'

-- Main Hyprland User Settings & Keyboard Configuration
-- Migrated from the former UserSettings.conf (Hyprland no longer loads .conf here).

hl.env("GDK_BACKEND", "wayland,x11,*")
hl.env("QT_QPA_PLATFORM", "wayland;xcb")
hl.env("SDL_VIDEODRIVER", "wayland")
hl.env("CLUTTER_BACKEND", "wayland")
hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")
-- Qt otherwise stays on the light Fusion style. qt6ct also covers Qt 5
-- here. paint_dolphin_theme.sh points that palette at the wallust Imperium theme.
hl.env("QT_QPA_PLATFORMTHEME", "qt6ct")

hl.config({
    general = {
        gaps_in = 6,
        -- Top, right, bottom, left: uniform; Waybar monitors get a tighter top (hyprland.lua).
        gaps_out = { top = 20, right = 20, bottom = 20, left = 20 },
        border_size = 2,
        resize_on_border = true,
        layout = "dwindle",
    },
    input = {
        kb_layout = "us",
        kb_variant = "",
        kb_options = "",
        repeat_delay = 250,
        repeat_rate = 35,
        sensitivity = 0,
        numlock_by_default = true,
        left_handed = false,
        follow_mouse = 1,
        float_switch_override_focus = false,
        touchpad = {
            natural_scroll = true,
        },
    },
    cursor = {
        no_warps = false,
        -- Hardware cursors on NVIDIA often come back dead after suspend, and
        -- the compositor then looks frozen on the lock screen.
        no_hardware_cursors = false,
    },
    binds = {
        workspace_back_and_forth = false,
        focus_preferred_method = 1,
        window_direction_monitor_fallback = true,
        movefocus_cycles_fullscreen = true,
    },
    dwindle = {
        preserve_split = true,
        special_scale_factor = 0.8,
    },
    misc = {
        vrr = 0,
        disable_hyprland_logo = true,
        -- Lets Super+Alt+L spawn a fresh hyprlock if the previous one died
        -- during resume ("Oopsie daisy") instead of wedging the session.
        allow_session_lock_restore = true,
    },
})
