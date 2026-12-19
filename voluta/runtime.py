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


SDDM_SHARE = Path('/var/lib/voluta')


def sddm_packet_dir(uid=None, share=SDDM_SHARE):
    """User-writable, greeter-readable copy of the login packet."""
    return share / f'sddm-{os.getuid() if uid is None else uid}'


def mirror_login_packet(source, target):
    """Copy the login packet for the greeter; theme.conf goes last.

    Returns False when the packet or a writable target is missing.
    """
    import tempfile
    settings = source / 'theme.conf'
    if not settings.is_file() or not target.is_dir() or not os.access(target, os.W_OK):
        return False
    names = sorted(path.name for path in source.iterdir()
                   if path.is_file() and not path.name.startswith('.') and path.name != 'theme.conf')
    for name in [*names, 'theme.conf']:
        data = (source / name).read_bytes()
        destination = target / name
        if destination.is_file() and destination.read_bytes() == data:
            continue
        with tempfile.NamedTemporaryFile(dir=target, delete=False) as output:
            output.write(data)
            temporary = Path(output.name)
        temporary.chmod(0o644)
        os.replace(temporary, destination)
    keep = set(names) | {'theme.conf'}
    for stale in target.iterdir():
        if stale.is_file() and stale.name not in keep:
            stale.unlink(missing_ok=True)
    return True


def publish_sddm(config):
    mirror_login_packet(config / 'wallust/assets/generated/login', sddm_packet_dir())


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
        sddm_stamp = None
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
                    from rgb import apply
                    apply(config_home(), hostname())
                    if signature != previous and settings['features']['browser']:
                        script = ROOT / 'hypr/UserScripts/paint_brave_theme.py'
                        if script.exists():
                            subprocess.run(['/usr/bin/python3', str(script)], timeout=30, check=False)
                    previous, last_try = signature, time.monotonic()
                if settings['features']['sddm']:
                    # The wallpaper hook may write the packet after the palette.
                    packet = config / 'wallust/assets/generated/login/theme.conf'
                    stamp = packet.stat().st_mtime_ns if packet.is_file() else None
                    if stamp != sddm_stamp:
                        publish_sddm(config)
                        sddm_stamp = stamp
                if time.monotonic() - last_keepalive >= 1.6:
                    last_keepalive = time.monotonic()
                    from rgb import keepalive
                    keepalive(config_home(), hostname())
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                print(f'Voluta palette: {error}', file=sys.stderr, flush=True)
            time.sleep(1)


DRM = Path('/sys/class/drm')


def connector_present(name):
    """False only when DRM lists connectors and this one is not connected."""
    statuses = {}
    for status in DRM.glob('card*-*/status'):
        connector = status.parent.name.split('-', 1)[1]
        try:
            statuses[connector] = statuses.get(connector) or status.read_text().strip() == 'connected'
        except OSError:
            return True
    return not statuses or statuses.get(name, False)


def waybar_output(pinned):
    """The first connected name of a connector or preference list, else None."""
    names = [pinned] if isinstance(pinned, str) else list(pinned or [])
    return next((name for name in names if connector_present(name)), None)


def main():
    if sys.argv[1] == 'watch':
        watch()
    elif sys.argv[1] == 'waybar':
        from cli import atomic_write

        data = json.loads(Path(sys.argv[2]).read_text())
        settings, _ = resolve(config_home(), hostname())
        # The first connected pinned connector carries the bar; with none
        # connected it falls back to every monitor (a host may boot elsewhere).
        pinned = waybar_output(settings.get('waybar_output'))
        if pinned:
            data['output'] = pinned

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
