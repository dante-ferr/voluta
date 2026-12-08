"""Explicit, bounded system integration installation; does not restart SDDM."""
import argparse
import configparser
import os
from pathlib import Path
import shutil
import subprocess

from cli import ROOT


def replace(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    saved = target.with_name(target.name + '.pre-voluta')
    if target.exists() and not saved.exists():
        shutil.copy2(target, saved)
    shutil.copy2(source, target)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('module', choices=('sddm', 'rgb'))
    parser.add_argument('--disable', action='store_true')
    parser.add_argument('--palette', type=Path)
    parser.add_argument('--root', type=Path, default=Path('/'), help='stage system files under a test root')
    args = parser.parse_args()
    if args.root == Path('/') and os.geteuid() != 0:
        raise SystemExit('System setup requires sudo')
    if args.module == 'rgb':
        target = args.root / 'etc/udev/rules.d/70-voluta-hyperx-mars.rules'
        if args.disable:
            target.unlink(missing_ok=True)
            saved = target.with_name(target.name + '.pre-voluta')
            if saved.exists():
                shutil.move(saved, target)
        else:
            replace(ROOT / 'integrations/70-voluta-hyperx-mars.rules', target)
        if args.root == Path('/'):
            subprocess.run(['udevadm', 'control', '--reload-rules'], check=True)
        print('Reconnect the keyboard to refresh access permissions')
    else:
        target = args.root / 'etc/sddm.conf.d/zz-voluta.conf'
        marker = target.with_name(target.name + '.voluta-created')
        if args.disable:
            target.unlink(missing_ok=True)
            marker.unlink(missing_ok=True)
            # Restore a pre-existing drop-in only when one was saved.
            backup = target.with_name(target.name + '.pre-voluta')
            if backup.exists():
                shutil.move(backup, target)
            return
        if args.palette is None or not args.palette.is_dir() or not (args.palette / 'theme.conf').is_file():
            raise SystemExit('Run `voluta update` first; SDDM needs the published login packet '
                             '(~/.config/wallust/assets/generated/login)')
        from runtime import mirror_login_packet, sddm_packet_dir
        theme = args.root / 'usr/share/sddm/themes/voluta'
        theme.mkdir(parents=True, exist_ok=True)
        replace(ROOT / 'sddm/Main.qml', theme / 'Main.qml')
        replace(ROOT / 'sddm/metadata.desktop', theme / 'metadata.desktop')
        # The same card files the session lock imports.
        for component in sorted((ROOT / 'session-lock/card').glob('*.qml')):
            replace(component, theme / 'card' / component.name)
        uid = int(os.environ.get('SUDO_UID', str(os.getuid())))
        share = args.root / 'var/lib/voluta'
        share.mkdir(parents=True, exist_ok=True)
        share.chmod(0o755)
        packet = sddm_packet_dir(uid, share)
        packet.mkdir(exist_ok=True)
        packet.chmod(0o755)
        if args.root == Path('/'):
            os.chown(packet, uid, -1)
        if not mirror_login_packet(args.palette, packet):
            raise SystemExit(f'Could not write {packet}')
        if args.root == Path('/'):
            for path in packet.iterdir():
                os.chown(path, uid, -1)
        for name, destination in (('theme.conf', packet / 'theme.conf'), ('shared', packet)):
            link = theme / name
            if link.is_symlink() or link.is_file():
                link.unlink()
            link.symlink_to(destination)
        wall = ROOT / 'hypr/assets/school-of-athens.jpg'
        if wall.exists():
            (theme / 'Backgrounds').mkdir(exist_ok=True)
            shutil.copy2(wall, theme / 'Backgrounds/wallpaper.jpg')
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and not marker.exists() and not target.with_name(target.name + '.pre-voluta').exists():
            shutil.copy2(target, target.with_name(target.name + '.pre-voluta'))
        if not target.exists():
            marker.touch()
        target.write_text('[Theme]\nCurrent=voluta\n')
        print('Voluta SDDM theme installed; the running login manager was not restarted')


if __name__ == '__main__':
    main()
