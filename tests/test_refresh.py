"""Fast-path checks for session refresh and Waybar decoration stamps."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load_decorations():
    path = ROOT / 'waybar/scripts/render-decorations.py'
    spec = importlib.util.spec_from_file_location('render_decorations', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DecorationStampTests(unittest.TestCase):
    def test_fingerprint_changes_with_mtime_and_stamp_requires_outputs(self):
        module = load_decorations()
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'glow.json'
            source.write_text('{}\n')
            first = module.stat_fingerprint([source])
            source.write_text('{}\n\n')
            second = module.stat_fingerprint([source])
            self.assertNotEqual(first, second)
            stamp = Path(directory) / '.inputs.stamp'
            output = Path(directory) / 'angel-paths.css'
            self.assertFalse(module.stamp_matches(stamp, second, [output]))
            stamp.write_text(second + '\n')
            self.assertFalse(module.stamp_matches(stamp, second, [output]))
            output.write_text('ok\n')
            self.assertTrue(module.stamp_matches(stamp, second, [output]))
            self.assertFalse(module.stamp_matches(stamp, first, [output]))


class PortalLinkTests(unittest.TestCase):
    def link_portals(self, config_home):
        env = {**os.environ, 'XDG_CONFIG_HOME': str(config_home), 'VOLUTA_LINK_PORTALS_ONLY': '1'}
        return subprocess.run(
            ['bash', str(ROOT / 'hypr/scripts/SetDefaultFileManager.sh')],
            env=env, text=True, capture_output=True)

    def test_portal_link_skips_files_already_reached_through_the_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / '.config'
            config.mkdir()
            portal = config / 'xdg-desktop-portal'
            portal.symlink_to(ROOT / 'xdg-desktop-portal')
            before = portal.readlink()
            result = self.link_portals(config)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(portal.readlink(), before)
            self.assertFalse((portal / 'hyprland-portals.conf').is_symlink())

    def test_portal_link_is_idempotent_for_a_real_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / '.config'
            result = self.link_portals(config)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ('hyprland-portals.conf', 'portals.conf'):
                link = config / 'xdg-desktop-portal' / name
                self.assertTrue(link.is_symlink(), name)
                self.assertEqual(link.resolve(), (ROOT / 'xdg-desktop-portal' / name).resolve())
            again = self.link_portals(config)
            self.assertEqual(again.returncode, 0, again.stderr)


if __name__ == '__main__':
    unittest.main()
