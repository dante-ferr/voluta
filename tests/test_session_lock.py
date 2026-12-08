"""Shared login card: packet publication, greeter mirror and lock wiring."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'voluta'))

import displays  # noqa: E402
import runtime  # noqa: E402
import surfaces  # noqa: E402

PALETTE = {'bg': (4, 2, 3), 'fg': (255, 166, 180), '1': (139, 59, 66), '2': (143, 77, 108), '4': (130, 15, 33)}


def conf(path):
    return dict(line.split('=', 1) for line in path.read_text().splitlines() if '=' in line)


class LoginPacketTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.assets = self.root / 'assets'
        self.assets.mkdir()
        (self.assets / 'session-frame.png').write_bytes(b'frame')
        (self.assets / 'session-glass.png').write_bytes(b'glass')
        (self.assets / 'session-content.json').write_text('{"left": 121, "top": 311, "width": 310, "height": 575}\n')
        self.wallpaper = self.root / 'wall.jpg'
        self.wallpaper.write_bytes(b'wallpaper')
        self.home = self.root / 'home'
        self.home.mkdir()

    def test_without_scene_art_the_packet_uses_the_session_frame(self):
        target = surfaces.publish_login_packet(self.assets, PALETTE, self.wallpaper, root=self.root, home=self.home)
        values = conf(target / 'theme.conf')
        self.assertEqual(values['bgColor'], '#040203')
        # A dim accent is lifted towards the ink until it reads on the background.
        accent = tuple(bytes.fromhex(values['accentColor'][1:]))
        self.assertEqual(accent, surfaces.readable(PALETTE['2'], PALETTE['bg'], PALETTE['fg']))
        self.assertGreater(accent, PALETTE['2'])
        self.assertEqual(values['accent2Color'], '#820f21')
        self.assertEqual(values['alertColor'], '#8b3b42')
        self.assertEqual((values['contentLeft'], values['contentHeight']), ('121', '575'))
        self.assertEqual((target / values['frame']).read_bytes(), b'frame')
        self.assertEqual((target / values['glass']).read_bytes(), b'glass')
        self.assertEqual((target / values['wallpaper']).read_bytes(), b'wallpaper')
        self.assertEqual(values['avatar'], '')
        self.assertEqual(values['scene'], '')

    def test_scene_packet_tints_every_sprite_and_measures_the_doorway(self):
        target = surfaces.publish_login_packet(self.assets, PALETTE, self.wallpaper, home=self.home)
        values = conf(target / 'theme.conf')
        self.assertEqual(values['scene'], '1')
        sources = {path.stem for path in (ROOT / surfaces.LOGIN_SCENE).glob('*.png')} - {surfaces.LOGIN_PORTAL}
        self.assertEqual({path.name[6:-4] for path in target.glob('scene-*.png')}, sources)
        from PIL import Image
        with Image.open(target / 'frame.png') as frame, Image.open(target / 'glass.png') as glass:
            self.assertEqual((int(values['frameWidth']), int(values['frameHeight'])), frame.size)
            left, top = int(values['contentLeft']), int(values['contentTop'])
            right = left + int(values['contentWidth'])
            bottom = top + int(values['contentHeight'])
            # The form rectangle lies wholly inside the doorway glass, which
            # fades out towards the threshold instead of ending in a hard edge.
            opening = glass.getchannel('A')
            for point in ((left, top), (right - 1, top)):
                self.assertGreater(opening.getpixel(point), 200, point)
            for point in ((left, bottom - 1), (right - 1, bottom - 1)):
                self.assertGreater(opening.getpixel(point), 0, point)
            foot = opening.getbbox()[3] - 1
            self.assertLess(opening.getpixel(((left + right) // 2, foot)), 8)
            self.assertGreater(int(values['contentWidth']), 200)
        # Unchanged palette and art skip the tinting pass.
        stamp = (target / 'scene-cloud.png').stat().st_mtime_ns
        surfaces.publish_login_packet(self.assets, PALETTE, self.wallpaper, home=self.home)
        self.assertEqual((target / 'scene-cloud.png').stat().st_mtime_ns, stamp)

    def test_avatar_and_fallback_wallpaper(self):
        (self.home / '.face').write_bytes(b'face')
        fallback = self.root / surfaces.LOGIN_FALLBACK_WALLPAPER
        fallback.parent.mkdir(parents=True)
        fallback.write_bytes(b'athens')
        target = surfaces.publish_login_packet(self.assets, PALETTE, None, root=self.root, home=self.home)
        values = conf(target / 'theme.conf')
        self.assertEqual((target / values['avatar']).read_bytes(), b'face')
        self.assertEqual((target / values['wallpaper']).read_bytes(), b'athens')

    def test_version_changes_with_palette(self):
        target = surfaces.publish_login_packet(self.assets, PALETTE, self.wallpaper, root=self.root, home=self.home)
        first = conf(target / 'theme.conf')['version']
        surfaces.publish_login_packet(self.assets, {**PALETTE, '2': (1, 2, 3)}, self.wallpaper, root=self.root, home=self.home)
        self.assertNotEqual(conf(target / 'theme.conf')['version'], first)

    def test_greeter_mirror_is_readable_and_prunes_stale_files(self):
        source = surfaces.publish_login_packet(self.assets, PALETTE, self.wallpaper, root=self.root, home=self.home)
        share = self.root / 'share'
        share.mkdir()
        (share / 'old.png').write_bytes(b'stale')
        self.assertTrue(runtime.mirror_login_packet(source, share))
        self.assertFalse((share / 'old.png').exists())
        self.assertFalse((share / '.wallpaper-version').exists())
        for path in share.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o644, path.name)
        self.assertEqual((share / 'theme.conf').read_text(), (source / 'theme.conf').read_text())
        self.assertFalse(runtime.mirror_login_packet(source, self.root / 'missing'))


MONITORS = [{'name': 'DP-2', 'model': 'Wide', 'serial': 'A1', 'width': 2560, 'height': 1440, 'transform': 0},
            {'name': 'HDMI-A-1', 'model': 'LG FULL HD', 'serial': 'B,2', 'width': 1920, 'height': 1080, 'transform': 1}]


class LoginDisplayTests(unittest.TestCase):
    def test_highest_resolution_wins_unless_a_connected_output_is_chosen(self):
        self.assertEqual(displays.choose(MONITORS[::-1])['name'], 'DP-2')
        self.assertEqual(displays.choose(MONITORS, 'HDMI-A-1')['name'], 'HDMI-A-1')
        self.assertEqual(displays.choose(MONITORS, 'DP-9')['name'], 'DP-2')

    def test_packet_carries_paintings_choice_and_rotation(self):
        with tempfile.TemporaryDirectory() as temp:
            target = surfaces.publish_login_packet(Path(temp), PALETTE, None, home=Path(temp),
                                                   main_display='HDMI-A-1', monitors=MONITORS)
            values = conf(target / 'theme.conf')
            self.assertEqual((values['mainDisplay'], values['mainModel'], values['mainSerial']),
                             ('HDMI-A-1', 'LG FULL HD', 'B2'))
            self.assertEqual(values['rotatedDisplays'], 'HDMI-A-1~LG FULL HD~B2~1')
            from PIL import Image
            for key, tall in (('artLandscape', False), ('artPortrait', True)):
                with Image.open(target / values[key]) as art:
                    self.assertEqual(art.height > art.width, tall)

    def test_selection_is_a_host_override_that_auto_removes(self):
        with tempfile.TemporaryDirectory() as temp:
            env = {**os.environ, 'HOME': temp, 'XDG_CONFIG_HOME': temp + '/config',
                   'XDG_STATE_HOME': temp + '/state', 'XDG_DATA_HOME': temp + '/data'}
            env.pop('HYPRLAND_INSTANCE_SIGNATURE', None)

            def voluta(*args):
                return subprocess.run([sys.executable, str(ROOT / 'voluta/cli.py'), '--host', 'box', *args],
                                      env=env, capture_output=True, text=True, check=True).stdout

            def chosen():
                return json.loads(voluta('show')).get('login', {}).get('main_display')

            voluta('init')
            voluta('login-display', 'set', 'DP-2')
            self.assertEqual(chosen(), 'DP-2')
            self.assertIn('DP-2', (Path(temp) / 'config/voluta/hosts/box.toml').read_text())
            voluta('login-display', 'auto')
            self.assertIsNone(chosen())
            # Processes started before an update keep the old schema, so the
            # public defaults must not introduce the section.
            self.assertNotIn('login', json.loads((ROOT / 'voluta/defaults.json').read_text()))


class LockWiringTests(unittest.TestCase):
    def test_greeter_and_lock_import_the_same_card(self):
        self.assertEqual((ROOT / 'sddm/card').resolve(), (ROOT / 'session-lock/card').resolve())
        for host in (ROOT / 'sddm/Main.qml', ROOT / 'session-lock/lock.qml'):
            text = host.read_text()
            self.assertIn('import "card"', text)
            self.assertIn('LoginCard {', text)
            self.assertIn('Backdrop {', text)
            self.assertIn('scenePacket:', text)
        card = (ROOT / 'session-lock/card/LoginCard.qml').read_text()
        self.assertEqual(card.count('Scene {'), 2)
        # Every sprite the scene names is published from the tracked art.
        scene = (ROOT / 'session-lock/card/Scene.qml').read_text()
        import re
        named = set(re.findall(r'\["([a-z-]+)", -?\d', scene))
        art = {path.stem for path in (ROOT / surfaces.LOGIN_SCENE).glob('*.png')}
        self.assertTrue(named)
        self.assertLessEqual(named, art)

    def test_card_references_name_real_card_members(self):
        # QML resolves `card.x` only at runtime; a typo (card.uubmit) breaks
        # the password field without any load error.
        import re
        card = (ROOT / 'session-lock/card/LoginCard.qml').read_text()
        members = set(re.findall(r'\b(?:property\s+\w+|signal|function)\s+(\w+)', card))
        members |= {'width', 'height', 'parent', 'x', 'y', 'visible', 'opacity'}
        for path in sorted((ROOT / 'session-lock/card').glob('*.qml')):
            used = set(re.findall(r'\bcard\.(\w+)', path.read_text()))
            self.assertFalse(used - members, path.name)

    def test_idle_and_resume_go_through_the_launcher(self):
        self.assertIn('lock_cmd = ~/.config/hypr/scripts/LockScreen.sh', (ROOT / 'hypr/hypridle.conf').read_text())
        launcher = (ROOT / 'hypr/scripts/LockScreen.sh').read_text()
        self.assertIn('run_hyprlock', launcher)
        self.assertIn('VOLUTA_LOCK_READY', launcher)

    def test_a_request_during_the_reveal_waits_instead_of_being_dropped(self):
        with tempfile.TemporaryDirectory() as temp:
            bin_dir = Path(temp) / 'bin'
            bin_dir.mkdir()
            for name, body in (('pgrep', 'exit 1'), ('hyprlock', f'touch "{temp}/locked"')):
                (bin_dir / name).write_text(f'#!/bin/sh\n{body}\n')
                (bin_dir / name).chmod(0o755)
            env = {**os.environ, 'XDG_RUNTIME_DIR': temp, 'XDG_STATE_HOME': temp + '/state',
                   'VOLUTA_LOCKER': 'hyprlock', 'PATH': f'{bin_dir}:{os.environ["PATH"]}'}
            lockfile = str(Path(temp) / 'voluta-session-lock.lock')
            request = ['bash', str(ROOT / 'hypr/scripts/LockScreen.sh')]
            for state, locks in (('ready', False), ('released', True)):
                (Path(temp) / 'voluta-lock.ready').write_text(state)
                holder = subprocess.Popen(['flock', lockfile, 'sleep', '1'])
                try:
                    subprocess.run(['sleep', '0.2'])
                    subprocess.run(request, env=env, check=True, timeout=15)
                finally:
                    holder.wait()
                self.assertEqual((Path(temp) / 'locked').exists(), locks, state)

    def test_desktop_pictures_exist_only_while_locked(self):
        with tempfile.TemporaryDirectory() as temp:
            bin_dir = Path(temp) / 'bin'
            bin_dir.mkdir()
            config = Path(temp) / 'config/session-lock'
            config.mkdir(parents=True)
            (config / 'lock.qml').write_text('')
            fakes = {
                'pgrep': 'exit 1',
                'busctl': 'echo "b false"',
                'hyprctl': '[ "$1" = monitors ] && echo "Monitor DP-1 (ID 0):" || echo false',
                'grim': 'for last; do :; done; echo picture > "$last"',
                'quickshell': f'stat -c %a "$VOLUTA_LOCK_SHOTS" > "{temp}/seen"; '
                              f'ls "$VOLUTA_LOCK_SHOTS" >> "{temp}/seen"; printf released > "$VOLUTA_LOCK_READY"',
            }
            for name, body in fakes.items():
                (bin_dir / name).write_text(f'#!/bin/sh\n{body}\n')
                (bin_dir / name).chmod(0o755)
            env = {**os.environ, 'XDG_RUNTIME_DIR': temp, 'XDG_STATE_HOME': temp + '/state',
                   'XDG_CONFIG_HOME': temp + '/config', 'VOLUTA_LOCKER': 'voluta',
                   'PATH': f'{bin_dir}:{os.environ["PATH"]}'}
            subprocess.run(['bash', str(ROOT / 'hypr/scripts/LockScreen.sh')], env=env, check=True, timeout=15)
            self.assertEqual((Path(temp) / 'seen').read_text().split(), ['700', 'DP-1.ppm'])
            self.assertFalse((Path(temp) / 'voluta-lock-shots').exists())

    def test_running_probe_reports_a_held_lock(self):
        with tempfile.TemporaryDirectory() as runtime_dir:
            env = {**os.environ, 'XDG_RUNTIME_DIR': runtime_dir}
            script = str(ROOT / 'hypr/scripts/LockScreen.sh')
            # pgrep may see a real hyprlock on a live desktop; only assert the flock path then.
            idle = subprocess.run(['bash', script, '--running'], env=env).returncode
            holder = subprocess.Popen(['flock', str(Path(runtime_dir) / 'voluta-session-lock.lock'), 'sleep', '5'])
            try:
                for _ in range(50):
                    if subprocess.run(['bash', script, '--running'], env=env).returncode == 0:
                        break
                    subprocess.run(['sleep', '0.05'])
                self.assertEqual(subprocess.run(['bash', script, '--running'], env=env).returncode, 0)
            finally:
                holder.terminate()
                holder.wait()
            if subprocess.run(['pgrep', '-x', 'hyprlock'], capture_output=True).returncode != 0:
                self.assertEqual(idle, 1)


if __name__ == '__main__':
    unittest.main()
