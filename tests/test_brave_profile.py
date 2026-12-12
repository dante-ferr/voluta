"""Read-only Brave profile checks, the managed policy and the launcher."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'voluta'))
import brave_profile
import deploy
import surfaces


def preferences(**overrides):
    data = {
        'extensions': {
            'theme': {'system_theme': 1, 'id': ''},
            'settings': {
                'aaa': {'location': 4, 'path': '/data/voluta/gallery'},
                'bbb': {'location': 4, 'path': '/data/voluta/other', 'disable_reasons': 1},
            },
        },
        'brave': {'darker_mode': False, 'tabs': {'vertical_tabs_enabled': True}},
    }
    data.update(overrides)
    return data


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.profile = Path(self.temp.name)

    def report(self, data):
        (self.profile / 'Preferences').write_text(json.dumps(data))
        before = (self.profile / 'Preferences').read_bytes()
        report = brave_profile.profile_report(self.profile, Path('/data/voluta/gallery'))
        self.assertEqual(before, (self.profile / 'Preferences').read_bytes())  # never written
        return {check['name']: check for check in report['checks']}

    def test_healthy_profile(self):
        checks = self.report(preferences())
        self.assertTrue(checks['GTK theme']['ok'])
        self.assertTrue(checks['Ultra dark theme off']['ok'])
        self.assertTrue(checks['Vertical tabs']['ok'])
        self.assertTrue(checks['Gallery']['ok'])

    def test_extension_loaded_from_checkout_is_flagged(self):
        data = preferences()
        data['extensions']['settings']['aaa'] = {'location': 4, 'path': '/home/me/voluta/brave/gallery'}
        gallery = self.report(data)['Gallery']
        self.assertFalse(gallery['ok'])
        self.assertIn('/data/voluta/gallery', gallery['note'])

    def test_installed_theme_overrides_gtk(self):
        data = preferences()
        data['extensions']['theme']['id'] = 'abcdef'
        self.assertFalse(self.report(data)['GTK theme']['ok'])

    def test_ultra_dark_is_flagged(self):
        data = preferences()
        data['brave']['darker_mode'] = True
        self.assertFalse(self.report(data)['Ultra dark theme off']['ok'])

    def test_missing_profile(self):
        report = brave_profile.profile_report(self.profile / 'none', Path('g'))
        self.assertFalse(report['found'])

    def test_policy_status(self):
        managed = self.profile / 'managed'
        self.assertEqual(brave_profile.policy_status(ROOT, managed), 'absent')
        managed.mkdir()
        (managed / brave_profile.POLICY_NAME).write_text('{}')
        self.assertEqual(brave_profile.policy_status(ROOT, managed), 'differs')
        (managed / brave_profile.POLICY_NAME).write_text(json.dumps(brave_profile.policy_document(ROOT)))
        self.assertEqual(brave_profile.policy_status(ROOT, managed), 'applied')

    def test_policy_keys_only_declutter(self):
        keys = set(brave_profile.policy_document(ROOT))
        self.assertEqual(keys, {'BraveRewardsDisabled', 'BraveWalletDisabled', 'BraveVPNDisabled', 'BraveAIChatEnabled'})

    def test_doctor_report_lists_brave_only_when_enabled(self):
        self.assertIsNone(deploy.brave_report({'browser': False}, self.profile))


class GtkFontTests(unittest.TestCase):
    def test_style_named_family_keeps_base_family_fallbacks_and_weight(self):
        sys.path.insert(0, str(ROOT / 'voluta'))
        import design
        light = design.resolve_design({'typography': {'ui': {
            'family': 'Monaspace Argon Light', 'fallback': ['JetBrains Mono', 'sans-serif']}}})
        block = design.gtk_font_block(light)
        self.assertIn('font-family: "Monaspace Argon Light", "Monaspace Argon", "JetBrains Mono", sans-serif;', block)
        self.assertIn('font-weight: 300;', block)
        self.assertIn('label,', block)
        self.assertEqual(design.split_weight('Oxanium'), ('Oxanium', None))
        self.assertNotIn('font-weight', design.gtk_font_block(design.resolve_design({})))


class ThemeTests(unittest.TestCase):
    def test_every_chromium_node_gets_the_palette_border(self):
        # Flat-layout Brave reads its toolbar bottom edge from an unnamed node.
        css = (ROOT / 'wallust/templates/colors-gtk.css').read_text()
        self.assertIn('.chromium, .chromium * { border-color: @imperium_border; }', css)


class LauncherTests(unittest.TestCase):
    def test_launcher_seeds_new_profile_with_vertical_tabs_and_gtk(self):
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp) / 'voluta'
            (data / 'gallery').mkdir(parents=True)
            (data / 'gallery/manifest.json').write_text('{}')
            fake = Path(temp) / 'brave'
            fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$0.args"\n')
            fake.chmod(0o755)
            env = dict(os.environ, XDG_DATA_HOME=temp, BRAVE=str(fake), PRISMWING_PROJECT_DIR=str(Path(temp) / 'none'))
            subprocess.run([str(ROOT / 'brave/launch.sh')], env=env, check=True)
            seeded = json.loads((data / 'brave-profile/Default/Preferences').read_text())
            self.assertEqual(seeded['extensions']['theme']['system_theme'], 1)
            self.assertTrue(seeded['brave']['tabs']['vertical_tabs_enabled'])
            args = (Path(temp) / 'brave.args').read_text()
            self.assertIn('DisableLoadExtensionCommandLineSwitch', args)
            self.assertIn(f'--load-extension={data}/gallery', args)


if __name__ == '__main__':
    unittest.main()
