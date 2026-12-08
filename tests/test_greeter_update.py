"""`voluta update` reinstalls the SDDM theme only when its files change."""
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'voluta'))

import deploy  # noqa: E402

SETTINGS = {'features': {'sddm': True, 'rgb': False}, 'rgb': {'devices': []}}


class GreeterUpdateTests(unittest.TestCase):
    def test_changed_theme_is_installed_once(self):
        manifest = {'system_modules': {'sddm': True}, 'sddm_stamp': 'old'}
        with patch.object(deploy.subprocess, 'run') as run:
            deploy.activate_system_modules(SETTINGS, manifest, False)
            deploy.activate_system_modules(SETTINGS, manifest, False)
        self.assertEqual(run.call_count, 1)
        self.assertIn('sddm', run.call_args.args[0])
        self.assertEqual(manifest['sddm_stamp'], deploy.sddm_stamp())

    def test_refused_sudo_keeps_the_update_going_and_retries(self):
        manifest = {'system_modules': {'sddm': True}}
        with patch.object(deploy.subprocess, 'run',
                          side_effect=subprocess.CalledProcessError(1, 'sudo')):
            deploy.activate_system_modules(SETTINGS, manifest, False)
        self.assertNotIn('sddm_stamp', manifest)

    def test_skipping_system_changes_never_runs_sudo(self):
        manifest = {'system_modules': {'sddm': True}}
        with patch.object(deploy.subprocess, 'run') as run:
            deploy.activate_system_modules(SETTINGS, manifest, True)
        run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
