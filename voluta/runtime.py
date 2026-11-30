"""Runtime consumers of companion settings; polling avoids coupling to generators."""
import fcntl
import getpass
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

from cli import ROOT, config_home, hostname, resolve


def publish_sddm(config):
    import re, tempfile
    target = Path(f'/var/lib/sddm/voluta-{os.getuid()}') / 'theme.conf'
    if not target.parent.is_dir() or not os.access(target.parent, os.W_OK):
        return
    text = (config / 'hypr/wallust/colors-shell.sh').read_text()
    colors = dict(re.findall(r"^(wc_\w+)=['\"]?([0-9a-fA-F]{6})['\"]?\s*$", text, re.M))
    if not all(key in colors for key in ('wc_bg', 'wc_fg', 'wc_1')):
        return
    with tempfile.NamedTemporaryFile(mode='w', dir=target.parent, delete=False) as output:
        output.write('[General]\nbgColor=#' + colors['wc_bg'] + '\nfgColor=#' + colors['wc_fg'] + '\naccentColor=#' + colors['wc_1'] + '\n')
        name = Path(output.name)
    name.chmod(0o644)
    os.replace(name, target)


def wallpaper_refresh_busy():
    """True while combined_wallust still owns the palette refresh lock."""
    runtime = os.environ.get('XDG_RUNTIME_DIR') or f'/run/user/{os.getuid()}'
    path = Path(runtime) / 'imperium-combined-wallust.lock'
    if not path.exists():
        return False
    try:
        with path.open('a+') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(handle, fcntl.LOCK_UN)
    except BlockingIOError:
        return True
    return False


def watch():
    runtime = os.environ.get('XDG_RUNTIME_DIR')
    instance = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE', '')
    if not runtime or not instance or '/' in instance:
        return
    with (Path(runtime) / ('voluta-palette-' + instance + '.lock')).open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        previous = None
        last_try = 0
        last_keepalive = 0
        while (Path(runtime) / 'hypr' / instance / '.socket2.sock').exists():
            try:
                settings, _ = resolve(config_home(), hostname())
                config = Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config'))
                palette = config / 'hypr/wallust/colors-shell.sh'
                signature = (palette.stat().st_mtime_ns, json.dumps(settings, sort_keys=True))
                # The wallpaper hook publishes the browser theme after Hyprland
                # reloads. Painting while it holds the lock emits the theme name
                # early, and that signal is dropped.
                defer = signature != previous and settings['features']['browser'] and wallpaper_refresh_busy()
                if not defer and (signature != previous or time.monotonic() - last_try > 30):
                    if signature != previous and settings['features']['sddm']:
                        publish_sddm(config)
                    from rgb import apply
                    apply(config_home(), hostname())
                    if signature != previous and settings['features']['browser']:
                        script = ROOT / 'hypr/UserScripts/paint_brave_theme.py'
                        if script.exists():
                            subprocess.run(['/usr/bin/python3', str(script)], timeout=30, check=False)
                    previous, last_try = signature, time.monotonic()
                if time.monotonic() - last_keepalive >= 1.6:
                    last_keepalive = time.monotonic()
                    from rgb import keepalive
                    keepalive(config_home(), hostname())
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                print(f'Voluta palette: {error}', file=sys.stderr, flush=True)
            time.sleep(1)


def main():
    if sys.argv[1] == 'watch':
        watch()
    elif sys.argv[1] == 'waybar':
        from cli import atomic_write

        data = json.loads(Path(sys.argv[2]).read_text())
        settings, _ = resolve(config_home(), hostname())
        if settings.get('waybar_output'):
            data['output'] = settings['waybar_output']

        # Start and end exactly at the windows' inner edges: the window grid
        # gap plus the border drawn inside each window.
        try:
            def option(name):
                return json.loads(subprocess.run(
                    ['hyprctl', '-j', 'getoption', name], capture_output=True,
                    text=True, timeout=3, check=True).stdout)
            css = option('general:gaps_out')['css'].split()
            gaps = [int(float(v)) for v in css]
            top, right, bottom, left = gaps if len(gaps) == 4 else gaps * 4
            border = int(option('general:border_size')['int'])
            data['margin-left'] = left + border
            data['margin-right'] = right + border
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            pass

        # Empty focus plate: home icon, machine name, user (portable per host).
        host = socket.gethostname().strip() or 'voluta'
        user = getpass.getuser().strip() or 'user'
        window = data.setdefault('hyprland/window', {})
        rewrite = dict(window.get('rewrite') or {})
        rewrite['^$'] = f'󰋜  {host}  ·  {user}'
        window['rewrite'] = rewrite

        target = Path(sys.argv[3])
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(target, data)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(f'Voluta runtime: {error}', file=sys.stderr)
        raise SystemExit(1)
