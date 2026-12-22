"""Setup tasks that are also exposed as `make <name>`; one implementation, two entry points."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VOLUTA = ROOT / "bin" / "voluta"

TASKS = {
    "browser": "enable Brave/Prismwing/Gallery publishing",
    "brave-policy": "optional: hide Brave Rewards, Wallet, VPN and Leo (sudo)",
    "brave-launcher": "optional: Voluta Brave entry with extensions preloaded",
    "karere": "install karere-custom-css for WhatsApp Web palette injection",
    "vesktop": "deploy, theme, and enable Vesktop transparency",
    "vscode": "give the VS Code interface the UI font (Custom UI Style, pacman hook via sudo)",
    "bb": "deploy, theme, and activate the Voluta palette in bb",
    "font": "switch the UI font theme: futuristic (Oxanium) or light (Monaspace Argon Light)",
}
FONT_THEMES = ("futuristic", "light")


def _run(*command):
    subprocess.run([str(part) for part in command], check=True)


def refresh_theme():
    _run(ROOT / "tools" / "refresh-theme.sh")


def run(name, argument=None):
    try:
        if name == "browser":
            _run(VOLUTA, "feature", "enable", "browser")
            refresh_theme()
            print("\n".join((
                "Published. In Brave: set theme to GTK, disable Ultra/Darker theme,",
                "then Load unpacked:",
                "  Prismwing  ~/Code/projects/prismwing/extension",
                "  Gallery    ~/.local/share/voluta/gallery",
                "Check progress with: voluta doctor")))
        elif name == "brave-policy":
            _run(sys.executable, ROOT / "tools" / "setup-brave.py", "policy")
        elif name == "brave-launcher":
            _run(sys.executable, ROOT / "tools" / "setup-brave.py", "launcher")
        elif name == "karere":
            _run(VOLUTA, "feature", "enable", "karere")
            _run(VOLUTA, "deps")
            # Wallust renders from the deployed templates, so ship them first.
            _run(VOLUTA, "update")
            refresh_theme()
            print("karere-custom-css replaces stock karere and loads ~/.config/karere/custom.css.\n"
                  "Reopen Karere if it was already running.")
        elif name == "vesktop":
            _run(VOLUTA, "update")
            refresh_theme()
            _run(sys.executable, ROOT / "tools" / "setup-vesktop.py")
            print("Vesktop reloads ~/.config/vesktop/themes/voluta.theme.css on every wallpaper change.\n"
                  "Rerun this command after closing Vesktop if it was open.")
        elif name == "vscode":
            _run(sys.executable, ROOT / "tools" / "setup-vscode.py")
            print("In VS Code, run \"Custom UI Style: Reload\" from the Command Palette.\n"
                  "Later font switches rewrite the patched workbench and restart a running editor.")
        elif name == "bb":
            _run(VOLUTA, "update")
            refresh_theme()
            _run(sys.executable, ROOT / "tools" / "setup-bb.py")
            print("Wallpaper changes rewrite ~/.bb/theme/voluta/theme.css and reapply it while voluta is active.\n"
                  "Restart bb after this command so the window starts with --transparent-window.")
        elif name == "font":
            _run(ROOT / "tools" / "font-theme.sh", argument)
        else:
            raise ValueError(f"unknown task {name}")
    except subprocess.CalledProcessError as error:
        return error.returncode or 1
    return 0
