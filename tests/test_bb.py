"""bb theme activation stays optional and does not install the app."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import importlib.machinery
import importlib.util

loader = importlib.machinery.SourceFileLoader("setup_bb", str(ROOT / "tools/setup-bb.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
setup_bb = importlib.util.module_from_spec(spec)
loader.exec_module(setup_bb)


class SetupBbTests(unittest.TestCase):
    def test_missing_theme_file_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "theme.css"
            self.assertEqual(setup_bb.apply("/usr/bin/bb", missing), 1)

    def test_theme_set_runs_when_the_file_exists(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "theme.css"
            path.write_text("--canvas: #000;\n")
            with patch.object(setup_bb.subprocess, "run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = ""
                run.return_value.stderr = ""
                self.assertEqual(setup_bb.apply("/home/dante/.bb/bin/bb", path), 0)
            run.assert_called_once_with(
                ["/home/dante/.bb/bin/bb", "theme", "set", "voluta"],
                capture_output=True,
                text=True,
            )

    def test_desktop_entry_adds_the_transparent_window_flag(self):
        stock = "[Desktop Entry]\nName=bb\nExec=bb-desktop %U\n"
        updated = setup_bb.desktop_contents(stock)
        self.assertIn("Exec=bb-desktop --transparent-window %U", updated)
        self.assertEqual(setup_bb.desktop_contents(updated), updated)

    def test_write_desktop_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bb-desktop.desktop"
            stock = "[Desktop Entry]\nExec=bb-desktop %U\n"
            self.assertTrue(setup_bb.write_desktop(path, stock))
            self.assertFalse(setup_bb.write_desktop(path, stock))
            self.assertIn("--transparent-window", path.read_text())


if __name__ == "__main__":
    unittest.main()
