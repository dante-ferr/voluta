"""VS Code Wallust Theme templates and settings editing."""
import importlib.util
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("setup_vscode", ROOT / "tools/setup-vscode.py")
setup_vscode = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup_vscode)


class VSCodeTests(unittest.TestCase):
    def test_templates_cover_the_extension_paths(self):
        toml = (ROOT / "wallust/wallust.toml").read_text()
        self.assertIn("'~/.cache/wallust/colors'", toml)
        self.assertIn("'~/.cache/wallust/colors.json'", toml)
        lines = (ROOT / "wallust/templates/colors-vscode").read_text().split()
        self.assertEqual(lines, [f"{{{{color{i}}}}}" for i in range(16)])
        rendered = re.sub(r"\{\{(\w+)\}\}", "#000000", (ROOT / "wallust/templates/colors-vscode.json").read_text())
        data = json.loads(rendered)
        self.assertEqual(set(data["special"]), {"background", "foreground", "cursor"})
        self.assertEqual(len(data["colors"]), 16)

    def test_set_theme_replaces_in_place_and_keeps_jsonc(self):
        text = '{\n  // mine\n  "workbench.colorTheme": "Tokyo Night",\n  "editor.fontSize": 13,\n}\n'
        updated = setup_vscode.set_theme(text, "Wallust")
        self.assertIn('"workbench.colorTheme": "Wallust",', updated)
        self.assertIn("// mine", updated)
        self.assertEqual(setup_vscode.set_theme(updated, "Wallust"), updated)

    def test_set_theme_inserts_when_missing(self):
        self.assertIn('"workbench.colorTheme": "Wallust"', setup_vscode.set_theme('{\n  "a": 1\n}\n', "Wallust"))
        self.assertIn('"workbench.colorTheme": "Wallust"', setup_vscode.set_theme("", "Wallust"))


if __name__ == "__main__":
    unittest.main()
