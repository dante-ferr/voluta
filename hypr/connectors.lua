-- connectors.lua - Which DRM connectors are connected right now.
-- Reads /sys/class/drm on every call (no Hyprland IPC during config load), so a
-- layout saved on one machine can be mapped onto the outputs present on another.
-- voluta/runtime.py connector_present follows the same rule for Waybar.
local M = {}

-- Returns a set of connected connector names, or nil when DRM lists nothing
-- (unknown: callers then keep the configured names unchanged).
function M.connected()
    local pipe = io.popen("for f in /sys/class/drm/card*-*/status; do [ -r \"$f\" ] && printf '%s %s\\n' \"${f%/status}\" \"$(cat \"$f\")\"; done 2>/dev/null")
    if not pipe then return nil end
    local listed, set = false, {}
    for line in pipe:lines() do
        local connector, status = line:match("/card%d+%-(%S+) (%S+)$")
        if connector then
            listed = true
            if status == "connected" then set[connector] = true end
        end
    end
    pipe:close()
    return listed and set or nil
end

function M.present(name)
    local set = M.connected()
    return set == nil or set[name] == true
end

-- First connected name of a connector or preference list, else nil.
function M.first(names)
    if type(names) == "string" then names = { names } end
    if type(names) ~= "table" then return nil end
    local set = M.connected()
    for _, name in ipairs(names) do
        if set == nil or set[name] then return name end
    end
    return nil
end

local function kind(name)
    return (name:gsub("%-%d+$", ""))
end

-- Map each configured connector that is not connected to a connected one that
-- no configured connector already names: same type first (HDMI-A-1 -> HDMI-A-2),
-- then any remaining output in name order. Returns { [configured] = actual }.
function M.remap(names)
    local set = M.connected()
    local map = {}
    if not set then return map end
    local free, claimed, missing = {}, {}, {}
    for _, name in ipairs(names) do
        if set[name] then claimed[name] = true end
    end
    for connector in pairs(set) do
        if not claimed[connector] then table.insert(free, connector) end
    end
    table.sort(free)
    for _, name in ipairs(names) do
        if not set[name] and not map[name] then table.insert(missing, name) end
    end
    local function take(name, same_kind)
        for i, connector in ipairs(free) do
            if not same_kind or kind(connector) == kind(name) then
                table.remove(free, i)
                map[name] = connector
                return
            end
        end
    end
    for _, name in ipairs(missing) do take(name, true) end
    for _, name in ipairs(missing) do
        if not map[name] then take(name, false) end
    end
    return map
end

return M
