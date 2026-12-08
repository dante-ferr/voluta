.pragma library
// Which screen carries the login card, shared by the greeter and the lock.
// Screens are Qt.application.screens or Quickshell.screens entries.

function pixels(screen) {
    const ratio = screen.devicePixelRatio || 1;
    return screen.width * screen.height * ratio * ratio;
}

// Model and serial survive the X11 greeter renaming connectors; the name is
// the last resort.
function find(screens, name, model, serial) {
    const all = Array.from(screens);
    if (model) {
        const same = all.filter(s => s.model === model);
        const exact = same.find(s => serial && s.serialNumber === serial);
        if (exact)
            return exact;
        if (same.length === 1)
            return same[0];
    }
    return all.find(s => s.name === name) || null;
}

function main(screens, name, model, serial) {
    const chosen = name ? find(screens, name, model, serial) : null;
    if (chosen)
        return chosen;
    let best = null;
    for (const screen of Array.from(screens)) {
        if (!best || pixels(screen) > pixels(best))
            best = screen;
    }
    return best;
}

function left(screen) { return screen.virtualX !== undefined ? screen.virtualX : screen.x; }
function top(screen) { return screen.virtualY !== undefined ? screen.virtualY : screen.y; }

// True only when this screen is certainly not the main one, so a doubt always
// leaves a password prompt. Mirrored screens all keep the card.
function secondary(screens, current, name, model, serial) {
    const chosen = main(screens, name, model, serial);
    if (!current || !current.name || !chosen || current.name === chosen.name)
        return false;
    const own = Array.from(screens).find(s => s.name === current.name);
    return !!own && (left(own) !== left(chosen) || top(own) !== top(chosen));
}

// Degrees to turn the greeter's content on a monitor Hyprland rotates but the
// greeter's X server does not. "rotated" is name~model~serial~transform|...
function rotation(screens, current, rotated, width, height) {
    if (!current || !current.name || !rotated)
        return 0;
    for (const entry of String(rotated).split("|")) {
        const [name, model, serial, transform] = entry.split("~");
        const found = find(screens, name, model, serial);
        if (!found || found.name !== current.name)
            continue;
        const turn = Number(transform) % 4;
        // A portrait screen is already rotated by the display server.
        if (turn % 2 === 1)
            return width > height ? (turn === 1 ? 270 : 90) : 0;
        return turn === 2 ? 180 : 0;
    }
    return 0;
}
