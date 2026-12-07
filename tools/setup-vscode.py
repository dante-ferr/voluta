#!/usr/bin/env python3
"""Install the Wallust Theme extension and select it in VS Code-family editors.

Wallust writes `~/.cache/wallust/colors` and `colors.json` (see wallust.toml);
the extension (saatvik333.wallust-theme) watches them and regenerates its
"Wallust" color theme live. This script only installs the extension when it is
missing and sets `workbench.colorTheme` in each editor's user settings.json. The
file is JSON with comments, so the key is edited in place and everything else,
including comments and trailing commas, is kept. A `.voluta-backup` copy is kept.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

EXTENSION = "saatvik333.wallust-theme"
THEME = os.environ.get("VOLUTA_VSCODE_THEME", "Wallust")
# (command, settings directory under XDG_CONFIG_HOME)
EDITORS = (("code", "Code"), ("code-oss", "Code - OSS"), ("codium", "VSCodium"), ("cursor", "Cursor"))
KEY = '"workbench.colorTheme"'


def config_home():
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))


def set_theme(text, theme=THEME):
    """Return settings text with workbench.colorTheme set to theme."""
    value = json.dumps(theme)
    pattern = re.compile(r'("workbench\.colorTheme"\s*:\s*)"(?:[^"\\]|\\.)*"')
    if pattern.search(text):
        return pattern.sub(lambda m: m[1] + value, text, count=1)
    stripped = text.strip()
    if not stripped:
        return "{\n  " + KEY + ": " + value + ",\n}\n"
    brace = text.index("{")
    return text[:brace + 1] + "\n  " + KEY + ": " + value + "," + text[brace + 1:]


def ensure_extension(command):
    listed = subprocess.run([command, "--list-extensions"], capture_output=True, text=True)
    if listed.returncode == 0 and EXTENSION in listed.stdout.lower().split():
        return True
    print(f"{command}: installing {EXTENSION}")
    return subprocess.run([command, "--install-extension", EXTENSION]).returncode == 0


def configure(command, directory):
    settings = config_home() / directory / "User/settings.json"
    if not shutil.which(command) and not settings.parent.is_dir():
        return None
    if shutil.which(command) and not ensure_extension(command):
        print(f"{command}: could not install {EXTENSION}; install it from the extensions view.", file=sys.stderr)
    text = settings.read_text() if settings.is_file() else ""
    updated = set_theme(text)
    if updated == text:
        print(f"{directory}: already uses the {THEME} theme.")
        return False
    settings.parent.mkdir(parents=True, exist_ok=True)
    if settings.is_file():
        settings.with_suffix(".json.voluta-backup").write_text(text)
    temporary = settings.with_suffix(".json.tmp")
    temporary.write_text(updated)
    temporary.replace(settings)
    print(f"{directory}: set workbench.colorTheme to {THEME}.")
    return True


def main():
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "wallust/colors"
    if not cache.is_file():
        print(f"{cache} is missing; run make theme first.", file=sys.stderr)
        return 1
    results = [configure(command, directory) for command, directory in EDITORS]
    if all(result is None for result in results):
        print("No VS Code-family editor found. Voluta does not install editors.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
