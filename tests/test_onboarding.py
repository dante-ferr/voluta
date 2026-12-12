import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'voluta'))
import cli
import onboarding


class OnboardingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        cli.atomic_write(self.dir / 'settings.toml', {'version': 1, 'features': {'obs': True}})

    def tearDown(self):
        self.tmp.cleanup()

    def test_every_registered_feature_is_offered_except_decided_ones(self):
        self.assertEqual(onboarding.pending_features(self.dir, 'h'), [n for n in cli.FEATURES if n != 'obs'])

    def test_new_feature_appears_without_picker_changes(self):
        cli.FEATURES['zzz_new'] = 'A brand new option'
        try:
            asked = []
            onboarding.choose(self.dir, 'h', ask=lambda q: asked.append(q) or 'y', out=open('/dev/null', 'w'))
        finally:
            del cli.FEATURES['zzz_new']
        self.assertTrue(any('zzz_new' in q for q in asked))

    def test_answers_persist_and_enter_keeps_default(self):
        answers = onboarding.choose(self.dir, 'h', ask=lambda q: 'y' if 'sddm' in q else '', out=open('/dev/null', 'w'))
        self.assertTrue(answers['sddm'])
        self.assertTrue(answers['dolphin'])
        self.assertFalse(answers['rgb'])
        saved = cli.read(self.dir / 'settings.toml')['features']
        self.assertTrue(saved['obs'])
        self.assertTrue(saved['sddm'])
        self.assertEqual(onboarding.pending_features(self.dir, 'h'), [])


if __name__ == '__main__':
    unittest.main()
