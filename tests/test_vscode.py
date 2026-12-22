"""VS Code interface font: settings editing, publishing and the pacman hook."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "voluta"))
import vscode

spec = importlib.util.spec_from_file_location("setup_vscode", ROOT / "tools/setup-vscode.py")
setup_vscode = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup_vscode)

LIGHT = {"typography": {"ui": {"family": "Monaspace Argon Light", "fallback": ["sans-serif"]}}}
FUTURISTIC = {"typography": {"ui": {"family": "Oxanium", "fallback": ["sans-serif"]}}}


class VSCodeTests(unittest.TestCase):
    def test_font_value_adds_the_base_family_of_a_style_name(self):
        self.assertEqual(vscode.font_value(LIGHT), '"Monaspace Argon Light", "Monaspace Argon", sans-serif')
        self.assertEqual(vscode.font_value(FUTURISTIC), '"Oxanium", sans-serif')

    def test_set_font_replaces_in_place_and_keeps_jsonc(self):
        text = ('{\n  // mine\n  "editor.fontFamily": "Fira Code",\n'
                '  "custom-ui-style.font.sansSerif": "Old",\n}\n')
        value = vscode.font_value(LIGHT)
        updated = vscode.set_font(text, value)
        self.assertIn("// mine", updated)
        self.assertIn('"editor.fontFamily": "Fira Code"', updated)
        self.assertIn(f'"custom-ui-style.font.sansSerif": {json.dumps(value)},', updated)
        self.assertEqual(vscode.set_font(updated, value), updated)

    def test_set_font_leaves_settings_that_did_not_opt_in(self):
        text = '{\n  "a": 1\n}\n'
        self.assertEqual(vscode.set_font(text, "Oxanium"), text)

    def test_set_font_inserts_on_opt_in(self):
        self.assertIn('"custom-ui-style.font.sansSerif": "Oxanium"', vscode.set_font('{\n  "a": 1\n}\n', "Oxanium", insert=True))
        self.assertIn('"custom-ui-style.font.sansSerif": "Oxanium"', vscode.set_font("", "Oxanium", insert=True))

    def test_hook_restores_ownership_after_upgrades(self):
        text = setup_vscode.hook_text("visual-studio-code-bin", Path("/usr/share/code"), "dante")
        self.assertIn("Operation = Upgrade", text)
        self.assertIn("Target = visual-studio-code-bin", text)
        self.assertIn("Exec = /usr/bin/chown -R dante /usr/share/code", text)

    def test_set_css_font_replaces_the_patched_sans_stack(self):
        css = (
            "body{font-family:system-ui}\n"
            "/* Custom UI Style Start */\n"
            "body {\n  --cus-sans: \"Monaspace Argon Light\", sans-serif;\n}\n"
            "/* Custom UI Style End */\n"
        )
        value = vscode.font_value(FUTURISTIC)
        updated = vscode.set_css_font(css, value)
        self.assertIn(f"--cus-sans: {value};", updated)
        self.assertNotIn("Monaspace", updated)
        self.assertEqual(vscode.set_css_font("body{}", value), "body{}")

    def test_patch_install_rewrites_css_and_checksum(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            css = root / vscode.WORKBENCH
            css.parent.mkdir(parents=True)
            css.write_text(
                "/* Custom UI Style Start */\n"
                "body { --cus-sans: \"Old\", sans-serif; }\n"
                "/* Custom UI Style End */\n"
            )
            product = root / "resources/app/product.json"
            product.write_text(json.dumps({
                "checksums": {"vs/workbench/workbench.desktop.main.css": "stale"},
            }))
            value = vscode.font_value(FUTURISTIC)
            self.assertTrue(vscode.patch_install(root, value))
            self.assertIn(f"--cus-sans: {value};", css.read_text())
            checksums = json.loads(product.read_text())["checksums"]
            self.assertEqual(
                checksums["vs/workbench/workbench.desktop.main.css"],
                vscode.file_checksum(css),
            )
            self.assertFalse(vscode.patch_install(root, value))

    def test_patch_install_rewrites_markdown_preview_webview_font(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            css = root / vscode.WORKBENCH
            css.parent.mkdir(parents=True)
            css.write_text(
                "/* Custom UI Style Start */\n"
                "body { --cus-sans: \"Oxanium\", sans-serif; }\n"
                "/* Custom UI Style End */\n"
            )
            webview = root / vscode.WEBVIEW
            webview.parent.mkdir(parents=True)
            webview.write_text(
                '.font-sans,.github-markdown-body{font-family:\\"Monaspace Argon Light\\", '
                '\\"Monaspace Argon\\", sans-serif!important}'
            )
            product = root / "resources/app/product.json"
            product.write_text(json.dumps({
                "checksums": {"vs/workbench/workbench.desktop.main.css": vscode.file_checksum(css)},
            }))
            value = vscode.font_value(FUTURISTIC)
            self.assertTrue(vscode.patch_install(root, value))
            self.assertIn(f"--cus-sans: {value};", css.read_text())
            self.assertIn(
                '.github-markdown-body{font-family:\\"Oxanium\\", sans-serif!important}',
                webview.read_text(),
            )
            self.assertNotIn("Monaspace", webview.read_text())
            self.assertFalse(vscode.patch_install(root, value))

    def test_set_js_font_replaces_notebook_stacks_and_keeps_the_editor_font(self):
        text = (
            ':host-context(.linux) { font-family: \\"Monaspace Argon Light\\", '
            '\\"Monaspace Argon\\", sans-serif, sans-serif; }\n'
            'font-family: Fira Code, Monaspace Argon;\n'
        )
        value = vscode.font_value(FUTURISTIC)
        updated = vscode.set_js_font(text, value)
        self.assertIn(
            ':host-context(.linux) { font-family: \\"Oxanium\\", sans-serif, sans-serif; }',
            updated,
        )
        self.assertIn("font-family: Fira Code, Monaspace Argon;", updated)
        self.assertNotIn("Monaspace Argon Light", updated)
        stock = ':host-context(.linux) { font-family: system-ui, "Ubuntu", "Droid Sans", sans-serif; }\n'
        self.assertIn(
            ':host-context(.linux) { font-family: \\"Oxanium\\", sans-serif, sans-serif; }',
            vscode.set_js_font(stock, value),
        )

    def test_patch_install_rewrites_notebook_javascript_font(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            css = root / vscode.WORKBENCH
            css.parent.mkdir(parents=True)
            css.write_text(
                "/* Custom UI Style Start */\n"
                "body { --cus-sans: \"Oxanium\", sans-serif; }\n"
                "/* Custom UI Style End */\n"
            )
            js = root / vscode.JS_FILES[0]
            js.write_text(
                ':host-context(.linux) { font-family: \\"Monaspace Argon Light\\", '
                '\\"Monaspace Argon\\", sans-serif, sans-serif; }\n'
            )
            product = root / "resources/app/product.json"
            product.write_text(json.dumps({
                "checksums": {
                    "vs/workbench/workbench.desktop.main.css": vscode.file_checksum(css),
                    "vs/workbench/workbench.desktop.main.js": "stale",
                },
            }))
            value = vscode.font_value(FUTURISTIC)
            self.assertTrue(vscode.patch_install(root, value))
            self.assertIn('\\"Oxanium\\", sans-serif', js.read_text())
            self.assertNotIn("Monaspace", js.read_text())
            checksums = json.loads(product.read_text())["checksums"]
            self.assertEqual(
                checksums["vs/workbench/workbench.desktop.main.js"],
                vscode.file_checksum(js),
            )
            self.assertFalse(vscode.patch_install(root, value))


if __name__ == "__main__":
    unittest.main()
