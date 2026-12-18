#!/usr/bin/env python3
"""Launch Brave with the Wallust palette on its tab groups and shorter vertical tab rows.

  run [args...]   start Brave (patched copy when available, stock otherwise)
  live            recolor the running patched Brave to the current palette
  prepare         build or refresh the patched copy and print its path
  install         put a `brave` shim in ~/.local/bin so every launcher uses `run`
  uninstall       remove that shim

`run` never blocks Brave: any failure falls back to the stock launcher and sends
a desktop notification. See docs/voluta/integrations/brave.md.
"""
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'voluta'))
import brave_groups

STOCK = '/usr/bin/brave'
MARKER = '# voluta-brave-colors shim'


def flag_list():
    """Mirror /usr/bin/brave, which reads one flag per line from brave-flags.conf."""
    config = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'brave-flags.conf'
    try:
        lines = config.read_text().splitlines()
    except OSError:
        return []
    return [line for line in lines if line.strip() and not line.lstrip().startswith('#')]


def notify(message):
    print(f'voluta-brave: {message}', file=sys.stderr)
    if shutil.which('notify-send'):
        subprocess.run(['notify-send', '-a', 'Voluta', 'Brave patches', message], check=False)


def socket_path():
    if os.environ.get('VOLUTA_BRAVE_SOCKET'):
        return Path(os.environ['VOLUTA_BRAVE_SOCKET'])
    runtime = os.environ.get('XDG_RUNTIME_DIR') or f'/run/user/{os.getuid()}'
    return Path(runtime) / 'voluta-brave-colors.sock'


def refresh_running(child, inode, state):
    """Rewrite the shades in the running browser to the current palette's accents."""
    where = brave_groups.paths()
    palette = brave_groups.read_palette(where['palette'])
    slots = brave_groups.plan(palette) if palette else []
    if not slots:
        return 'skip no usable palette'
    wanted = [{'name': slot['name'], 'color': slot['color']} for slot in slots]
    try:
        counts = brave_groups.live_patch(child, inode, state['current'], wanted)
    except (OSError, ValueError) as error:
        return f'error {error}'
    state['current'] = wanted
    brave_groups.publish_slots(where, state['executable'], wanted)
    return f'ok {sum(counts.values())} sites'


def bind_socket(path):
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(path))
    server.listen(4)
    server.settimeout(0.5)
    return server


def supervise(executable, command, environment):
    """Run Brave as a child so its colors can change live, then mirror its exit.

    Yama only lets a process write another's memory when it is an ancestor, so
    the launcher stays alive beside the browser. It exits when Brave does. If a
    supervisor already serves this session, Brave starts unsupervised and joins
    that browser, as it would anyway.
    """
    path = socket_path()
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        server.bind(str(path))
    except OSError:
        probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            probe.connect(str(path))
            probe.close()
            os.execve(command[0], command, environment)
        except OSError:
            path.unlink(missing_ok=True)
            server.bind(str(path))
    server.listen(4)
    server.settimeout(0.5)
    inode_of_socket = os.stat(path).st_ino
    where = brave_groups.paths()
    try:
        current = json.loads(where['stamp'].read_text())['slots']
    except (OSError, ValueError, KeyError):
        current = []
    inode = os.stat(executable).st_ino
    child = os.fork()
    if child == 0:
        server.close()
        os.execve(command[0], command, environment)
    state = {'current': current, 'executable': executable}
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, lambda received, _frame: os.kill(child, received))
    status = 0
    while True:
        done, result = os.waitpid(child, os.WNOHANG)
        if done:
            status = os.waitstatus_to_exitcode(result)
            break
        # systemd-tmpfiles ages out idle files under /run/user, sockets included,
        # which leaves a live supervisor unreachable. Bind again when it is gone.
        try:
            intact = os.stat(path).st_ino == inode_of_socket
        except OSError:
            intact = False
        if not intact:
            try:
                server.close()
                server = bind_socket(path)
                inode_of_socket = os.stat(path).st_ino
            except OSError:
                pass
        try:
            connection, _address = server.accept()
        except (socket.timeout, OSError):
            continue
        with connection:
            connection.settimeout(2)
            try:
                if connection.recv(64).strip() == b'refresh':
                    connection.sendall((refresh_running(child, inode, state) + '\n').encode())
            except OSError:
                pass
    path.unlink(missing_ok=True)
    sys.exit(status if status >= 0 else 128 - status)


def live():
    """Ask the supervising launcher to recolor its running browser; quiet if none."""
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(4)
    try:
        client.connect(str(socket_path()))
        client.sendall(b'refresh\n')
        reply = client.recv(256).decode().strip()
    except OSError:
        return 1
    print(reply)
    return 0 if reply.startswith('ok') else 1


def start_cava_bridge():
    # Gallery's spectrum reads system audio through this local bridge; it is a no-op when already running.
    bridge = Path(__file__).resolve().with_name('cava-bridge.py')
    if bridge.is_file() and shutil.which('cava'):
        subprocess.Popen([sys.executable, str(bridge)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)


def run(arguments):
    start_cava_bridge()
    try:
        executable = brave_groups.ensure(warn=notify)
    except (OSError, ValueError) as error:
        notify(f'using stock Brave ({error})')
        executable = None
    if executable is None:
        os.execv(STOCK, [STOCK, *arguments])
    environment = dict(os.environ, CHROME_VERSION_EXTRA='stable')
    command = [str(executable), *brave_groups.with_old_group_colors([*flag_list(), *arguments])]
    if os.environ.get('VOLUTA_BRAVE_LIVE') == '0':
        os.execve(command[0], command, environment)
    supervise(executable, command, environment)


def shim_path():
    return Path.home() / '.local/bin/brave'


def install():
    # The shim must run from a stable path, so it points at the deployed copy.
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    script = data / 'voluta/current/brave/groups.py'
    if not script.is_file():
        script = Path(__file__).resolve()
    shim = shim_path()
    if shim.exists() and MARKER not in shim.read_text(errors='ignore'):
        print(f'{shim} exists and is not a Voluta shim; not replacing it.', file=sys.stderr)
        return 1
    shim.parent.mkdir(parents=True, exist_ok=True)
    shim.write_text(f'#!/bin/sh\n{MARKER}\nexec python3 {script} run "$@"\n')
    shim.chmod(0o755)
    print(f'Wrote {shim}. Quit Brave completely, then open it again.')
    return 0


def uninstall():
    shim = shim_path()
    if shim.exists() and MARKER in shim.read_text(errors='ignore'):
        shim.unlink()
        print(f'Removed {shim}.')
    return 0


def main(argv):
    command, rest = (argv[1], argv[2:]) if len(argv) > 1 else ('', [])
    if command == 'run':
        run(rest)
    if command == 'live':
        return live()
    if command == 'prepare':
        executable = brave_groups.ensure(warn=notify)
        print(executable if executable else 'stock')
        return 0 if executable else 1
    if command == 'install':
        return install()
    if command == 'uninstall':
        return uninstall()
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
