"""Custom tab-group colors for Brave, taken from the Wallust palette.

The same copy also carries the shorter vertical tab rows (`brave_tabs.py`).

Chromium accepts only nine named group colors and compiles their values into the
executable. In dark mode the group text, chip fill and underline all derive from
each color's Google "300" shade. Voluta therefore runs a patched *copy* of
Brave's executable in which six of those shades carry palette accents:

* `/opt/brave-bin` is never modified; every other file is linked from it.
* The copy is rebuilt when Brave updates or the palette changes (about a second).
* If the patch cannot be verified, callers run the stock browser instead.

`grey`, `blue` and `red` stay stock: their shades appear in too many unrelated
places to replace safely. Light mode keeps Brave's own colors.
"""
import json
import math
import mmap
import os
from pathlib import Path
import re
import shutil
import tempfile

import brave_tabs

# Dark-mode "300" shade that Brave compiles in for each recolorable group color.
SLOTS = (
    ('pink', 'FF8BCB'),
    ('purple', 'C58AF9'),
    ('cyan', '78D9EC'),
    ('orange', 'FCAD70'),
    ('green', '81C995'),
    ('yellow', 'FDD663'),
)
# Brave 158 holds 4 to 14 copies of each shade; a very different count means the
# constants moved and the patch must not be trusted.
EXPECTED_SITES = (2, 24)
MIN_LIGHTNESS = 0.76  # the shade is also the chip's text color on a dark fill
MIN_CHROMA = 0.04
STAMP_VERSION = 6  # 3: vertical tab rows; 4: rows matched by shape, misses recorded; 5: struct-store color sites; 6: color feature check


def _linear(channel):
    value = channel / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _encode(value):
    value = max(0.0, min(1.0, value))
    return 255 * (12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055)


def to_oklab(color):
    red, green, blue = (_linear(int(color[index:index + 2], 16)) for index in (0, 2, 4))
    l = (0.4122214708 * red + 0.5363325363 * green + 0.0514459929 * blue) ** (1 / 3)
    m = (0.2119034982 * red + 0.6806995451 * green + 0.1073969566 * blue) ** (1 / 3)
    s = (0.0883024619 * red + 0.2817188376 * green + 0.6299787005 * blue) ** (1 / 3)
    return (
        0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
    )


def from_oklab(lightness, a, b):
    l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (lightness - 0.0894841775 * a - 1.291485548 * b) ** 3
    channels = (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
    )
    return ''.join('%02X' % round(_encode(channel)) for channel in channels)


def _hue_gap(a, b):
    return abs((a - b + math.pi) % (2 * math.pi) - math.pi)


def accents(palette, count=len(SLOTS)):
    """Pick distinct, legible accents (six hex digits, no '#') from palette colors.

    Colors keep their hue. Dark ones are lifted to a readable lightness. When
    the palette has fewer hues than slots, lighter and darker variants fill in.
    """
    candidates = []
    for color in dict.fromkeys(item.lstrip('#').upper() for item in palette):
        lightness, a, b = to_oklab(color)
        chroma = math.hypot(a, b)
        if chroma >= MIN_CHROMA and lightness >= 0.25:
            candidates.append((color, math.atan2(b, a), chroma, lightness))
    chosen = []
    while candidates and len(chosen) < count:
        if chosen:
            pick = max(candidates, key=lambda item: min(_hue_gap(item[1], other[1]) for other in chosen))
        else:
            pick = max(candidates, key=lambda item: item[2])
        chosen.append(pick)
        candidates.remove(pick)
    if not chosen:
        return []
    result = []
    for index in range(count):
        _color, hue, chroma, lightness = chosen[index % len(chosen)]
        lap = index // len(chosen)
        target = max(lightness, MIN_LIGHTNESS)
        if target > lightness:
            chroma = min(chroma * 1.25, 0.14)
        target = min(0.95, target + 0.07 * lap) if lap % 2 == 0 else max(MIN_LIGHTNESS - 0.08, target - 0.08 * lap)
        result.append(from_oklab(target, chroma * math.cos(hue), chroma * math.sin(hue)))
    return result


def read_palette(path):
    """Read the Prismwing/Wallust palette JSON, or None when absent or invalid."""
    try:
        colors = json.loads(Path(path).read_text(encoding='utf-8')).get('colors')
    except (OSError, ValueError, AttributeError):
        return None
    if isinstance(colors, dict):
        colors = list(colors.values())
    if not isinstance(colors, list) or not all(isinstance(c, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', c) for c in colors):
        return None
    return colors or None


def plan(palette):
    """Map each recolorable shade to a palette accent: [{name, original, color}]."""
    chosen = accents(palette)
    if len(chosen) < len(SLOTS):
        return []
    return [{'name': name, 'original': original, 'color': color}
            for (name, original), color in zip(SLOTS, chosen)]


def is_color_site(data, offset):
    """True when the four bytes at `offset` are a color Brave really uses.

    The same bytes also occur inside unrelated instructions (a call or jump
    displacement ending in 0xFF is enough) and in a name table sorted by value;
    rewriting those corrupts code or breaks a binary search. Two shapes are real:
    an entry of a palette table (4-byte aligned, followed by another full-alpha
    ARGB value), the immediate of a `mov r32, imm32` (opcode B8 to BF), and the
    immediate of a `movl $imm32, disp8(reg)` struct store (C7, ModRM 40 to 47;
    Brave 1.101 builds some group colors this way).
    """
    if offset >= 1 and 0xB8 <= data[offset - 1] <= 0xBF:
        return True
    if offset >= 3 and data[offset - 3] == 0xC7 and 0x40 <= data[offset - 2] <= 0x47:
        return True
    return offset % 4 == 0 and offset + 8 <= len(data) and data[offset + 7] == 0xFF


# Brave 1.101 draws group colors from a newer set of shades unless this feature is off.
# The patched shades belong to the older set, so the patched copy starts with it off.
OLD_COLORS_FEATURE = 'TabGroupColorRefresh'


def with_old_group_colors(arguments):
    """Return `arguments` with OLD_COLORS_FEATURE added to the one --disable-features list.

    Chromium honors only the last --disable-features switch, so existing ones are merged.
    """
    prefix = '--disable-features='
    features, rest = [OLD_COLORS_FEATURE], []
    for argument in arguments:
        if argument.startswith(prefix):
            features += [name for name in argument[len(prefix):].split(',') if name]
        else:
            rest.append(argument)
    return [*rest, prefix + ','.join(dict.fromkeys(features))]


def has_old_colors_feature(executable):
    """True when Brave still names OLD_COLORS_FEATURE, so turning it off can still bring back the old shades."""
    with open(executable, 'rb') as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
        return data.find(OLD_COLORS_FEATURE.encode() + b'\0') != -1


def _argb(color):
    return bytes.fromhex(color)[::-1] + b'\xff'  # little-endian 0xFFRRGGBB


def patch_executable(source, destination, slots, missing_tabs=None):
    """Copy `source` to `destination` with shades replaced; return sites per color.

    Raises ValueError, leaving no destination, if any shade is missing or its
    count is implausible. Tab-row edits that cannot be placed do not fail the
    copy; their names are added to `missing_tabs`. The write goes to a temporary file and is renamed, so a
    running browser never sees a half-written executable.
    """
    source, destination = Path(source), Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=destination.parent, prefix='.brave-patch-')
    os.close(handle)
    try:
        shutil.copyfile(source, temporary)
        shutil.copymode(source, temporary)
        counts = {}
        with open(temporary, 'r+b') as file, mmap.mmap(file.fileno(), 0) as data:
            found = []
            for slot in slots:
                pattern = re.compile(re.escape(_argb(slot['original'])))
                offsets = [match.start() for match in pattern.finditer(data) if is_color_site(data, match.start())]
                counts[slot['name']] = len(offsets)
                if not EXPECTED_SITES[0] <= len(offsets) <= EXPECTED_SITES[1]:
                    raise ValueError(f"{slot['name']}: found {len(offsets)} sites, expected "
                                     f'{EXPECTED_SITES[0]} to {EXPECTED_SITES[1]}')
                found.append((offsets, _argb(slot['color'])))
            # Replacements come from offsets found before any write, so a new
            # color equal to another old shade cannot be replaced twice.
            for offsets, replacement in found:
                for offset in offsets:
                    data[offset:offset + 4] = replacement
            missing = brave_tabs.apply(data)
            if missing_tabs is not None:
                missing_tabs.extend(missing)
            data.flush()
        os.replace(temporary, destination)
        return counts
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def mapped_sites(pid, inode, colors):
    """Offsets of ARGB patterns inside the running executable's mappings: [(address, pattern)]."""
    patterns = [_argb(color) for color in colors]
    found = []
    with open(f'/proc/{pid}/maps') as maps, open(f'/proc/{pid}/mem', 'rb', 0) as memory:
        for line in maps:
            fields = line.split()
            if len(fields) < 5 or int(fields[4]) != inode or 'r' not in fields[1]:
                continue
            start, end = (int(part, 16) for part in fields[0].split('-'))
            address = start
            while address < end:
                size = min(8 << 20, end - address)
                try:
                    memory.seek(address)
                    chunk = memory.read(size)
                except (OSError, ValueError):
                    break
                for pattern in patterns:
                    index = chunk.find(pattern)
                    while index != -1:
                        if is_color_site(chunk, index):
                            found.append((address + index, pattern))
                        index = chunk.find(pattern, index + 1)
                if address + size >= end:
                    break
                address += size - 8  # overlap so an entry across chunks is not missed
    return sorted(set(found))


def live_patch(pid, inode, current, wanted):
    """Rewrite the shades in a running browser's memory; return sites changed per color.

    `current` and `wanted` are slot lists ({name, color}). The browser must be a
    descendant of the caller (Yama ptrace scope). Nothing is written unless every
    changed shade is found a plausible number of times.
    """
    old = {slot['name']: slot['color'] for slot in current}
    changes = [(old[slot['name']], slot['color'], slot['name']) for slot in wanted
               if slot['name'] in old and old[slot['name']] != slot['color']]
    if not changes:
        return {}
    sites = mapped_sites(pid, inode, [before for before, _after, _name in changes])
    plan_writes, counts = [], {}
    for before, after, name in changes:
        pattern = _argb(before)
        offsets = [address for address, found in sites if found == pattern]
        counts[name] = len(offsets)
        if not EXPECTED_SITES[0] <= len(offsets) <= EXPECTED_SITES[1]:
            raise ValueError(f'{name}: found {len(offsets)} live sites')
        plan_writes += [(address, _argb(after)) for address in offsets]
    with open(f'/proc/{pid}/mem', 'r+b', 0) as memory:
        for address, replacement in plan_writes:
            memory.seek(address)
            memory.write(replacement)
    return counts


def publish_slots(where, executable, slots):
    """Tell Prismwing which colors the browser started from `executable` displays."""
    _write_json(where['slots'], {'exe': str(executable), 'slots': [
        {'name': slot['name'], 'color': '#' + slot['color'].lstrip('#')} for slot in slots]})


def sync_links(source_directory, overlay, executable_name='brave'):
    """Link every file of the real install except the executable, dropping stale links."""
    overlay.mkdir(parents=True, exist_ok=True)
    wanted = {entry.name for entry in source_directory.iterdir() if entry.name != executable_name}
    for entry in overlay.iterdir():
        if entry.name != executable_name and entry.name not in wanted and not entry.name.startswith('.brave-patch-'):
            entry.unlink() if entry.is_symlink() or entry.is_file() else shutil.rmtree(entry)
    for name in wanted:
        link = overlay / name
        target = source_directory / name
        if link.is_symlink() and os.readlink(link) == str(target):
            continue
        if link.is_symlink() or link.exists():
            link.unlink()
        link.symlink_to(target)


def locate_source(launcher='/usr/bin/brave'):
    """Find the real install directory: override, then the launcher's exec line, then /opt."""
    override = os.environ.get('VOLUTA_BRAVE_SOURCE')
    if override:
        return Path(override)
    try:
        match = re.search(r'^exec\s+(/\S+/brave)\b', Path(launcher).read_text(), re.M)
    except OSError:
        match = None
    return Path(match.group(1)).parent if match else Path('/opt/brave-bin')


def paths(environ=os.environ):
    data = Path(environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / 'voluta/brave-colors'
    config = Path(environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'prismwing'
    return {
        'overlay': data / 'bin', 'stamp': data / 'stamp.json',
        'palette': config / 'palette.json', 'slots': config / 'group_slots.json',
    }


def _signature(source_executable):
    info = source_executable.stat()
    return {'path': str(source_executable.resolve()), 'size': info.st_size, 'mtime_ns': info.st_mtime_ns}


def _write_json(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(document, indent=2) + '\n', encoding='utf-8')
    os.replace(temporary, path)


def ensure(source_directory=None, where=None, warn=lambda message: None):
    """Make the patched executable current; return its path, or None to use stock Brave.

    Also publishes `group_slots.json` for Prismwing, naming the executable so the
    extension can tell a patched browser from a stock one launched elsewhere.
    """
    where = where or paths()
    source_directory = Path(source_directory) if source_directory else locate_source()
    source_executable = source_directory / 'brave'
    palette = read_palette(where['palette'])
    if palette is None or not source_executable.is_file():
        return None
    slots = plan(palette)
    if not slots:
        return None
    overlay = where['overlay']
    executable = overlay / 'brave'
    wanted = {'version': STAMP_VERSION, 'source': _signature(source_executable),
              'rows': [brave_tabs.ROW_HEIGHT, brave_tabs.ROW_GAP],
              'slots': [{'name': s['name'], 'color': s['color']} for s in slots]}
    try:
        current = json.loads(where['stamp'].read_text())
    except (OSError, ValueError):
        current = None
    recorded = dict(current) if isinstance(current, dict) else None
    missing = recorded.pop('missing', []) if recorded else []
    feature = recorded.pop('feature', True) if recorded else True
    if recorded != wanted or not executable.is_file():
        sync_links(source_directory, overlay)
        missing = []
        patch_executable(source_executable, executable, slots, missing)
        feature = has_old_colors_feature(source_executable)
        _write_json(where['stamp'], {**wanted, 'missing': missing, 'feature': feature})
    # Remind on every start until a Voluta update finds the places again.
    if missing:
        warn(f"keeping Brave's vertical tab spacing (not found: {', '.join(missing)})")
    if not feature:
        warn(f"this Brave no longer has the {OLD_COLORS_FEATURE} switch, so tab groups may keep their stock colors")
    publish_slots(where, executable, wanted['slots'])
    return executable
