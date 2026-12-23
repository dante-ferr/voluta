"""Background policy, shared output publication and preference preservation."""
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "voluta"))
import cli
import theme


class ThemeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        home = self.root / "home"
        home.mkdir()
        environment = patch.dict(os.environ, {"HOME": str(home), "XDG_STATE_HOME": str(self.root / "state")})
        environment.start()
        self.addCleanup(environment.stop)
        reapply = patch.object(theme, "reapply_bb_theme", return_value=False)
        reapply.start()
        self.addCleanup(reapply.stop)
        vscode_sync = patch.object(theme.vscode, "sync_installs", return_value=False)
        vscode_sync.start()
        self.addCleanup(vscode_sync.stop)
        self.config = self.root / "config"
        self.settings = self.config / "voluta"
        self.cache = self.root / "cache"
        self.shell = self.write("hypr/wallust/colors-shell.sh", "wc_bg='0A1515'\nwc_fg='80BAED'\nwc_15='80BAED'\nwc_0='0C1C1C'\nwc_1='54222B'\n")

    def write(self, relative, text):
        path = self.config / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def publish(self):
        return theme.publish(self.config, self.cache, self.settings, "test-host")

    def test_vscode_font_follows_the_ui_font_once_opted_in(self):
        opted = self.write("Code/User/settings.json", '{\n  "custom-ui-style.font.sansSerif": "Old",\n}\n')
        other = self.write("VSCodium/User/settings.json", '{\n  "a": 1\n}\n')
        self.publish()
        self.assertNotIn('"Old"', opted.read_text())
        self.assertIn("sans-serif", opted.read_text())
        self.assertEqual(other.read_text(), '{\n  "a": 1\n}\n')

    def test_vscode_colors_json_gets_the_resolved_background(self):
        path = self.cache / "wallust/colors.json"
        path.parent.mkdir(parents=True)
        path.write_text('{"special": {"background": "#0A1515", "foreground": "#80BAED"}, "colors": {}}')
        self.publish()
        data = json.loads(path.read_text())
        self.assertNotEqual(data["special"]["background"].lower(), "#0a1515")
        self.assertEqual(data["special"]["foreground"], "#80BAED")
        self.assertFalse(self.publish() and json.loads(path.read_text()) != data)

    def test_default_outputs_share_rgb_and_preserve_accents_and_alpha(self):
        gtk = self.write("hypr/wallust/colors-gtk.css", "@define-color imperium_source_bg #0A1515;\n@define-color imperium_bg #0A1515;\n")
        css = self.write("waybar/wallust/colors-waybar.css", "@define-color background #0A1515;\n@define-color background-alt rgba(10,21,21,0.25);\n@define-color color0 #0A1515;\n")
        kitty = self.write("kitty/kitty-themes/01-Wallust.conf", "background #0a1515\nactive_tab_background #0a1515\nforeground #80baed\n")
        rofi = self.write("rofi/wallust/colors-rofi.rasi", "normal-background: #0a1515;\nbackground: rgba(10,21,21,0.7);\nselected-normal-background: #54222b;\n")
        limusic = self.write("limusic/matugen.css", "html.matugen-theme {\n --background: #0A1515;\n --card: color-mix(in oklab, #80BAED 6%, #0A1515);\n --primary: #54222B;\n}\n")
        karere = self.write("karere/custom.css", "--voluta-canvas: #0A1515;\n--voluta-ink: #80BAED;\n--voluta-out: color-mix(in oklab, #54222B 28%, #0A1515);\ncolor: #80BAED;\n")
        self.assertTrue(self.publish())
        self.assertEqual(theme.read_palette(self.shell)["bg"], (6, 14, 14))
        self.assertEqual(theme.read_palette(self.shell)["source_bg"], (10, 21, 21))
        self.assertIn("imperium_bg #060e0e;", gtk.read_text())
        self.assertIn("background #060e0e;", css.read_text())
        self.assertIn("rgba(6,14,14,0.25)", css.read_text())
        self.assertIn("color0 #0A1515", css.read_text())
        self.assertIn("active_tab_background #060e0e", kitty.read_text())
        self.assertIn("rgba(6,14,14,0.7)", rofi.read_text())
        self.assertIn("selected-normal-background: #54222b", rofi.read_text())
        self.assertIn("--background: #060e0e;", limusic.read_text())
        self.assertIn("6%, #060e0e)", limusic.read_text())
        self.assertIn("--primary: #54222B;", limusic.read_text())
        self.assertIn("--voluta-canvas: #060e0e;", karere.read_text())
        self.assertIn("28%, #060e0e)", karere.read_text())
        self.assertIn("--voluta-ink: #80BAED;", karere.read_text())
        self.assertIn("color: #80BAED;", karere.read_text())
        exported = json.loads((self.cache / "voluta/theme.json").read_text())
        self.assertEqual(exported["background"], "#060e0e")
        self.assertEqual(exported["typography"]["ui"]["family"], "Oxanium")
        self.assertEqual(exported["typography"]["mono"]["family"], "Monaspace Argon")
        self.assertEqual(exported["typography"]["display"]["family"], "Cinzel")
        self.assertEqual(exported["glass"]["body_alpha"], 102)
        self.assertEqual(exported["glass"]["chrome_alpha"], 191)
        self.assertEqual(exported["shape"]["radius_md_px"], 6)
        css_export = (self.cache / "voluta/theme.css").read_text()
        self.assertIn("--voluta-font-ui:", css_export)
        self.assertIn("--voluta-radius-md:", css_export)
        sh_export = (self.cache / "voluta/theme.sh").read_text()
        self.assertIn("voluta_font_ui='Oxanium'", sh_export)
        self.assertIn("voluta_glass_chrome_alpha='191'", sh_export)
        self.assertFalse(self.publish(), "repeated publication must not darken twice or rewrite outputs")

    def test_walltag_palette_tracks_shared_background(self):
        walltag = self.write(
            "walltag/wallust/colors-walltag.css",
            "@define-color imperium_source_bg #0A1515;\n@define-color imperium_bg #0A1515;\n",
        )
        self.assertTrue(self.publish())
        self.assertIn("imperium_bg #060e0e;", walltag.read_text())

    def test_walltag_template_maps_libadwaita_tokens(self):
        text = (ROOT / "wallust/templates/colors-walltag.css").read_text()
        self.assertIn("@define-color window_bg_color @imperium_bg;", text)
        self.assertIn("@define-color accent_color @imperium_accent;", text)
        self.assertIn("@define-color imperium_bg {{background}};", text)
        self.assertIn("--window-bg-color: @imperium_bg;", text)
        self.assertIn("--accent-bg-color: @imperium_accent;", text)
        self.assertIn("background-color: @imperium_bg;", text)

    def test_karere_canvas_is_translucent_and_content_opaque(self):
        text = (ROOT / "wallust/templates/colors-karere.css").read_text()
        self.assertIn("--voluta-glass: {{background}}61;", text)
        self.assertIn("--WDS-app-wash: var(--voluta-glass) !important;", text)
        self.assertIn("--WDS-systems-chat-background-wallpaper: transparent !important;", text)
        self.assertIn("--voluta-canvas: {{background}};", text)
        self.assertIn("background-color: transparent !important;", text)
        self.assertIn("--WDS-surface-default: var(--voluta-raised) !important;", text)
        self.assertIn("[data-id] *", text)
        self.assertIn("div:has(> .x1g5lz36) {", text)
        self.assertIn("feMorphology", text)
        self.assertIn("filter: url(\"data:image/svg+xml", text)
        self.assertIn("--WDS-systems-bubble-surface-outgoing: var(--voluta-out) !important;", text)
        self.assertIn("--WDS-content-default: var(--voluta-ink) !important;", text)
        self.assertIn("--WDS-content-default-RGB: {{ink | rgb}} !important;", text)
        self.assertIn("--primary: var(--voluta-ink) !important;", text)
        self.assertIn("color: {{ink}};", text)
        self.assertNotIn("opacity: 0", text)
        self.assertNotIn("{{ink}}a", text)
        self.assertNotIn("{{accent}}a", text)
        gtk = (ROOT / "wallust/templates/colors-karere-gtk.css").read_text()
        self.assertIn("headerbar:not(.chromium),", gtk)
        self.assertIn("headerbar:not(.chromium) label.title", gtk)
        self.assertIn("entry:not(.chromium),", gtk)
        self.assertIn("textview:not(.chromium) text", gtk)
        self.assertIn("button.flat:not(.chromium)", gtk)
        self.assertNotIn("\nentry,\n", gtk)
        self.assertIn("@define-color voluta_bg {{background}};", gtk)
        self.assertIn("@define-color voluta_fg {{ink}};", gtk)
        self.assertNotIn(".voluta headerbar", gtk)
        self.assertNotIn("window.voluta-canvas", gtk)
        self.assertNotIn("opacity:", gtk)
        self.assertIn("window.karere:not(.chromium),", gtk)
        self.assertIn("backdrop-filter: blur(24px);", gtk)

    def test_bb_template_maps_wallust_tokens_without_fixed_colors(self):
        text = (ROOT / "wallust/templates/colors-bb.css").read_text()
        self.assertIn("--canvas: {{background}};", text)
        self.assertIn("--primary: {{accent}};", text)
        self.assertIn("--ansi-0: {{color0}};", text)
        self.assertIn("--radius: 0px;", text)
        self.assertIn("--voluta-glass: {{background}}cc;", text)
        self.assertIn("--voluta-glass-side: {{background}}e6;", text)
        self.assertIn("--sidebar: var(--voluta-glass-side);", text)
        self.assertIn("--muted-foreground: color-mix(in oklab, var(--ink) 92%, var(--canvas));", text)
        self.assertIn("--subtle-foreground: color-mix(in oklab, var(--ink) 78%, var(--canvas));", text)
        self.assertIn("[data-sidebar-sticky-stack] [data-sidebar-sticky-tier]::before", text)
        self.assertIn(
            '[data-sidebar="panel"][data-vaul-drawer-direction][data-state="closed"]'
            ':not([data-vaul-animate="false"])',
            text,
        )
        self.assertIn("[data-page-scroll-viewport] :has(+ [data-scroll-footer])", text)
        self.assertNotIn("[data-scroll-attached]", text)
        self.assertIn("black calc(100% - 16.5rem)", text)
        self.assertIn("transparent calc(100% - 3.25rem)", text)
        self.assertIn("animation-timeline: scroll(nearest block);", text)
        self.assertIn("mask-position: 0 1000000px;", text)
        self.assertIn("main[class~=\"bg-background\"] form[class~=\"bg-background\"]", text)
        self.assertIn("background-color: transparent;", text)
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b", text), "no fixed colors")

    def test_bb_follows_the_shared_background_fonts_and_selection(self):
        css = Path.home() / ".bb/theme/voluta/theme.css"
        css.parent.mkdir(parents=True)
        css.write_text(
            "--canvas: #0A1515;\n--ink: #80BAED;\n--primary: #54222B;\n"
            "--primary-foreground: #0A1515;\n--font-sans: \"Old\", sans-serif;\n"
            "--radius: 8px;\n"
        )
        self.assertTrue(self.publish())
        text = css.read_text()
        self.assertIn("--canvas: #060e0e;", text)
        self.assertIn("--ink: #80BAED;", text)
        palette = theme.read_palette(self.shell)
        highlight, selected = ("#%02x%02x%02x" % value for value in theme.selection_colors(palette, (6, 14, 14)))
        self.assertIn(f"--primary: {highlight};", text)
        self.assertIn(f"--primary-foreground: {selected};", text)
        self.assertIn('--font-sans: "Oxanium"', text)
        self.assertIn("--radius: 0px;", text)
        self.assertFalse(self.publish())

    def test_vesktop_follows_the_shared_background(self):
        template = (ROOT / "wallust/templates/colors-vesktop.css").read_text()
        self.assertIn("--voluta-glass: {{background}}80;", template)
        self.assertIn("--voluta-canvas: {{background}};", template)
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b", template), "no fixed colors")
        self.publish()
        css = self.write("vesktop/themes/voluta.theme.css", "--voluta-glass: #0A151599;\n--voluta-canvas: #0A1515;\n--voluta-accent: #54222B;\n")
        self.assertTrue(self.publish())
        text = css.read_text()
        self.assertIn("--voluta-glass: #060e0e99;", text)
        self.assertIn("--voluta-canvas: #060e0e;", text)
        self.assertIn("--voluta-accent: #54222B;", text)
        self.assertIn("--font-primary: \"Oxanium\"", text)
        self.assertIn("/* @@voluta-design:start */", text)
        self.assertFalse(self.publish())

    def test_policy_change_recolors_published_surfaces_but_not_palette_slots(self):
        css = self.write("waybar/wallust/colors-waybar.css", "@define-color background #0A1515;\n@define-color color0 #0A1515;\n")
        quickshell = self.write("quickshell/qml_color.json", '{"windowBackground": "#0A1515"}\n')
        self.publish()
        self.write("voluta/settings.json", json.dumps({"version": 1, "appearance": {"background": {"darken": 0}}}))
        self.assertTrue(self.publish())
        self.assertIn("background #0c1c1c;", css.read_text())
        self.assertIn("color0 #0A1515;", css.read_text())
        self.assertIn('"#0c1c1c"', quickshell.read_text())

    def test_brave_and_vesktop_share_the_vivid_selection(self):
        accents = {4: "0F2739", 5: "2D9071"}
        self.write("hypr/wallust/colors-shell.sh", "wc_bg='0B1418'\nwc_fg='B2AFBE'\n" + "".join(
            f"wc_{i}='{accents.get(i, '293637')}'\n" for i in range(16)))
        gtk = self.write("hypr/wallust/colors-gtk.css", (ROOT / "wallust/templates/colors-gtk.css").read_text())
        vesktop = self.write("vesktop/themes/voluta.theme.css", "--voluta-selection: var(--voluta-accent);\n--voluta-selection-fg: var(--voluta-canvas);\n")
        self.publish()
        palette = theme.read_palette(self.shell)
        highlight, text = ("#%02x%02x%02x" % value for value in theme.selection_colors(palette, palette["bg"]))
        self.assertIn(f"@define-color imperium_selection {highlight};", gtk.read_text())
        self.assertIn(f"@define-color imperium_selection_fg {text};", gtk.read_text())
        self.assertIn(f"--voluta-selection: {highlight};", vesktop.read_text())
        self.assertIn(f"--voluta-selection-fg: {text};", vesktop.read_text())
        self.assertFalse(self.publish())

    def test_dull_dark_accents_are_lifted_until_readable(self):
        highlight, text = theme.selection_colors({"1": (53, 22, 19), "fg": (200, 200, 200)}, (2, 3, 4))
        self.assertGreaterEqual(theme._contrast(highlight, text), 4.5)
        self.assertGreater(highlight[0], highlight[1])

    def test_limusic_song_layer_does_not_show_the_page_under_it(self):
        text = (ROOT / "wallust/templates/colors-limusic.css").read_text()
        self.assertIn("--background: {{background}}a6;", text)
        self.assertIn("html.matugen-theme:has([data-np-view]) main", text)
        self.assertIn("html.matugen-theme [data-np-view]", text)
        self.assertIn("background-color: transparent;", text)
        self.assertIn("section.fixed.inset-0.z-40.bg-background) div.relative.flex.h-screen.flex-col", text)

    def test_limusic_follows_the_recorded_source_background(self):
        self.publish()
        css = self.write("limusic/matugen.css", "--background: #0A1515e0;\n--sidebar: #0a1515e0;\n--primary-foreground: #0A1515;\n--primary: #54222B;\n")
        self.assertTrue(self.publish())
        text = css.read_text()
        self.assertIn("--background: #060e0ee0;", text)
        self.assertIn("--sidebar: #060e0ee0;", text)
        self.assertIn("--primary-foreground: #060e0e;", text)
        self.assertNotIn("#060e0ee0e", text)
        self.assertIn("--primary: #54222B;", text)
        self.assertFalse(self.publish())

    def test_host_override_uses_palette_token_and_preserves_shared_settings(self):
        shared = self.write("voluta/settings.json", json.dumps({"version": 1, "appearance": {"background": {"darken": 0.5}}}))
        self.write("voluta/hosts/test-host.json", json.dumps({"version": 1, "appearance": {"background": {"source": "color0", "darken": 0.25}}}))
        original = shared.read_bytes()
        self.publish()
        self.assertEqual(theme.read_palette(self.shell)["bg"], (9, 21, 21))
        self.assertEqual(shared.read_bytes(), original)

    def test_invalid_policy_is_rejected_before_publication(self):
        original = self.shell.read_bytes()
        for invalid in ({"darken": 2}, {"darken": True}, {"source": "color16"}, {"source": "#112233"}):
            with self.subTest(invalid=invalid):
                self.write("voluta/settings.json", json.dumps({"version": 1, "appearance": {"background": invalid}}))
                with self.assertRaises(ValueError):
                    self.publish()
                self.assertEqual(self.shell.read_bytes(), original)

    def test_cli_theme_override_does_not_clobber_other_preferences(self):
        path = self.settings / "settings.toml"
        path.parent.mkdir(parents=True, exist_ok=True)
        cli.atomic_write(path, {"version": 1, "apps": {"terminal": "example"}})
        cli.main(["--config-dir", str(self.settings), "--host", "test-host", "theme", "set", "background.darken", "0.2"])
        self.assertEqual(cli.read(path)["apps"], {"terminal": "example"})
        previous = path.read_bytes()
        with self.assertRaises(ValueError):
            cli.main(["--config-dir", str(self.settings), "theme", "set", "background.darken", "2"])
        self.assertEqual(path.read_bytes(), previous)
        cli.main(["--config-dir", str(self.settings), "theme", "reset", "background.darken"])
        self.assertEqual(cli.resolve(self.settings, "test-host")[0]["appearance"]["background"]["darken"], 0.5)

    def test_design_tokens_rewrite_marked_styles_and_conf(self):
        waybar_source = (
            '* {\n'
            '    border: none;\n'
            '    border-radius: 0px; /* Strict 0px sharp geometric corners */\n'
            '    font-family: "Cinzel", "JetBrainsMono Nerd Font", "FiraCode Nerd Font", serif, monospace;\n'
            '    font-size: 11.5px;\n'
            '    font-weight: 700;\n'
            '    letter-spacing: 0.8px;\n'
            '    min-height: 0;\n'
            '}\n'
            '#window {\n    border-top-right-radius: 13px;\n}\n'
        )
        waybar = self.write("waybar/style.css", waybar_source)
        swaync = self.write(
            "swaync/style.css",
            '* {\n'
            '    /* @@voluta-tokens:start */\n'
            '    border-radius: 0px;\n'
            '    font-family: "Monaspace Argon", monospace;\n'
            '    font-size: 10pt;\n'
            '    font-weight: 400;\n'
            '    letter-spacing: 0;\n'
            '    text-shadow: none;\n'
            '    box-shadow: none;\n'
            '    /* @@voluta-tokens:end */\n'
            '}\n',
        )
        calendar = self.write(
            "gsimplecal/gtk.css",
            'calendar {\n'
            '    /* @@voluta-font:start */\n'
            '    font-family: "Oxanium", sans-serif;\n'
            '    /* @@voluta-font:end */\n'
            '}\n',
        )
        kitty = self.write(
            "kitty/kitty.conf",
            'font_family      family="Monaspace Argon" style="Regular"\n'
            'bold_font        family="Monaspace Argon" style="Bold"\n'
            'italic_font      family="Monaspace Argon" style="Italic"\n'
            'bold_italic_font family="Monaspace Argon" style="Bold Italic"\n'
            'font_size        10\n',
        )
        rofi = self.write("rofi/config.rasi", 'font: "JetBrains Mono 12";\n')
        gtk = self.write("gtk-4.0/gtk.css", "window { color: red; }\n")
        self.write(
            "voluta/settings.json",
            json.dumps({
                "version": 1,
                "appearance": {
                    "typography": {
                        "ui": {"family": "Oxanium", "size_pt": 12},
                        "mono": {"family": "Monaspace Argon", "size_pt": 11},
                        "display": {"family": "Cinzel", "size_pt": 12, "weight": 700, "letter_spacing_px": 1},
                    },
                    "shape": {"radius_xl_px": 10, "radius_sharp_px": 0},
                    "glass": {"chrome_alpha": 180},
                },
            }),
        )
        self.assertTrue(self.publish())
        self.assertEqual(waybar.read_text(), waybar_source)
        self.assertIn("font-size: 11.5px;", waybar.read_text())
        self.assertIn("border-top-right-radius: 13px;", waybar.read_text())
        self.assertNotIn("@@voluta-tokens", waybar.read_text())
        self.assertIn('font-family: "Monaspace Argon"', swaync.read_text())
        self.assertIn("font-size: 11pt;", swaync.read_text())
        self.assertIn('font-family: "Oxanium"', calendar.read_text())
        self.assertIn('font_size        11', kitty.read_text())
        self.assertIn('font: "Monaspace Argon 12";', rofi.read_text())
        self.assertIn("@@voluta-design:start", gtk.read_text())
        self.assertIn('font-family: "Oxanium"', gtk.read_text())
        exported = json.loads((self.cache / "voluta/theme.json").read_text())
        self.assertEqual(exported["glass"]["chrome_alpha"], 180)
        self.assertEqual(exported["shape"]["radius_xl_px"], 10)

    def test_invalid_design_token_is_rejected(self):
        self.write("voluta/settings.json", json.dumps({"version": 1}))
        with self.assertRaises(ValueError):
            self.write(
                "voluta/settings.json",
                json.dumps({"version": 1, "appearance": {"glass": {"body_alpha": 300}}}),
            )
            cli.read(self.settings / "settings.json")
        self.write("voluta/settings.json", json.dumps({"version": 1}))
        with self.assertRaises(ValueError):
            cli.main([
                "--config-dir", str(self.settings), "theme", "set",
                "glass.body_alpha", "300",
            ])


if __name__ == "__main__":
    unittest.main()
