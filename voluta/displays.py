"""Which display carries the login prompt, and how the greeter finds it.

The setting names a Hyprland connector. The SDDM greeter runs on X11, where
connector names and rotation differ, so the packet also carries each monitor's
model and serial and the ones Hyprland rotates.
"""
import json
import os
from pathlib import Path
import re
import subprocess

from cli import config_home, hostname, resolve
from theme import write_changed


def configured_main(directory=None, host=None):
    try:
        settings, _ = resolve(directory or config_home(), hostname(host))
    except (OSError, ValueError, TypeError):
        return ''
    return settings.get('login', {}).get('main_display') or ''


def live_monitors():
    """Hyprland's monitors, or None outside a Hyprland session."""
    try:
        result = subprocess.run(['hyprctl', '-j', 'monitors'], capture_output=True,
                                text=True, timeout=3, check=True)
        found = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return found if isinstance(found, list) and found else None


def choose(monitors, wanted=''):
    """The configured monitor when connected, else the one with the most pixels."""
    for monitor in monitors:
        if monitor['name'] == wanted:
            return monitor
    return max(monitors, key=lambda m: m['width'] * m['height'], default=None)


def clean(value):
    # theme.conf is read by QSettings and split on these separators in QML.
    return re.sub(r'[^A-Za-z0-9 ._:+()/-]', '', str(value or '')).strip()


def packet_values(target, wanted, monitors=None):
    """theme.conf keys; the last seen monitors are kept for refreshes without Hyprland."""
    cache = Path(target) / '.displays.json'
    if monitors is None:
        monitors = live_monitors()
    if monitors is None:
        try:
            monitors = json.loads(cache.read_text())
        except (OSError, ValueError):
            monitors = []
    else:
        keep = ('name', 'model', 'serial', 'width', 'height', 'transform')
        monitors = [{key: m.get(key) for key in keep} for m in monitors]
        write_changed(cache, json.dumps(monitors) + '\n')
    main = next((m for m in monitors if m['name'] == wanted), {})
    rotated = '|'.join('~'.join((clean(m['name']), clean(m.get('model')), clean(m.get('serial')),
                                 str(int(m['transform']))))
                       for m in monitors if m.get('transform'))
    return {'mainDisplay': clean(wanted), 'mainModel': clean(main.get('model')),
            'mainSerial': clean(main.get('serial')), 'rotatedDisplays': rotated}


def republish(directory, host):
    """Rewrite the login packet (and the greeter's copy) after a selection."""
    from deploy import deployment_lock, locations
    from runtime import publish_sddm
    from surfaces import current_wallpaper, publish_login_packet
    from theme import preferred_background, read_palette

    config = locations()[0]
    colors = config / 'hypr/wallust/colors-shell.sh'
    if not colors.is_file():
        return False
    with deployment_lock():
        palette = read_palette(colors)
        palette['bg'] = preferred_background(palette, directory, host)
        publish_login_packet(config / 'wallust/assets/generated', palette, current_wallpaper(config),
                             main_display=configured_main(directory, host))
        publish_sddm(config)
    return True


def dispatch(args, directory, host):
    from cli import atomic_write, host_write_path, read, settings_initialized, write_layer_path

    monitors = live_monitors()
    if args.action != 'list':
        if not settings_initialized(directory, host):
            raise ValueError('initialize settings first: voluta init')
        if args.action == 'set':
            names = [m['name'] for m in monitors or []]
            if not args.output:
                raise ValueError('set requires a connector name; see voluta login-display')
            if monitors and args.output not in names:
                raise ValueError(f"no connected display {args.output}; found: {', '.join(names)}")
        path = (host_write_path(directory, host) if args.scope == 'host'
                else write_layer_path(directory, 'settings'))
        data = read(path) or {'version': 1}
        node = data.setdefault('login', {})
        if args.action == 'set':
            node['main_display'] = args.output
        else:
            node.pop('main_display', None)
            # A lower layer may still pin a display; null overrides it.
            if args.scope == 'host' and configured_main(directory, host):
                node['main_display'] = None
        if not node:
            del data['login']
        atomic_write(path, data)
        if republish(directory, host):
            print('Login screen updated')
    wanted = configured_main(directory, host)
    if not monitors:
        print(f"Login display: {wanted or 'automatic'} (start Hyprland to list monitors)")
        return 0
    main = choose(monitors, wanted)
    for monitor in monitors:
        mark = '*' if monitor is main else ' '
        print(f"{mark} {monitor['name']}  {monitor['width']}x{monitor['height']}  {monitor.get('model', '')}")
    if wanted and main['name'] != wanted:
        print(f'{wanted} is not connected; using the highest resolution')
    else:
        print('Chosen by you' if wanted else 'Automatic: highest resolution')
    return 0
