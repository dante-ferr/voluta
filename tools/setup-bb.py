#!/usr/bin/env python3
"""Activate the Voluta theme in bb and enable a transparent desktop window.

bb stores the active palette on the server. This command reads
`~/.bb/theme/voluta/theme.css` and runs `bb theme set voluta`. It also writes
`~/.local/share/applications/bb-desktop.desktop` so the launcher starts
`bb-desktop --transparent-window`. Without that flag the Linux window stays
opaque and the theme alpha never reaches the compositor. It does not install bb.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys

THEME = "voluta"
SYSTEM_DESKTOP = Path("/usr/share/applications/bb-desktop.desktop")
TRANSPARENT_EXEC = "Exec=bb-desktop --transparent-window %U"
STOCK_EXEC = "Exec=bb-desktop %U"


def theme_path():
    return Path.home() / ".bb/theme" / THEME / "theme.css"


def desktop_path():
    data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return data / "applications/bb-desktop.desktop"


def bb_cli():
    found = shutil.which("bb")
    if found:
        return found
    local = Path.home() / ".bb/bin/bb"
    if local.is_file() and os.access(local, os.X_OK):
        return str(local)
    return None


def desktop_contents(source_text=None):
    if source_text is None:
        if SYSTEM_DESKTOP.is_file():
            source_text = SYSTEM_DESKTOP.read_text()
        else:
            source_text = (
                "[Desktop Entry]\n"
                "Name=bb\n"
                f"{STOCK_EXEC}\n"
                "Terminal=false\n"
                "Type=Application\n"
                "Icon=bb-desktop\n"
                "StartupWMClass=bb\n"
                "Comment=Electron shell for bb\n"
                "Categories=Development;\n"
            )
    if TRANSPARENT_EXEC in source_text:
        return source_text
    if STOCK_EXEC in source_text:
        return source_text.replace(STOCK_EXEC, TRANSPARENT_EXEC, 1)
    lines = []
    replaced = False
    for line in source_text.splitlines(keepends=True):
        if not replaced and line.startswith("Exec="):
            ending = "\n" if line.endswith("\n") else ""
            lines.append(TRANSPARENT_EXEC + ending)
            replaced = True
        else:
            lines.append(line)
    if not replaced:
        if source_text and not source_text.endswith("\n"):
            source_text += "\n"
        return source_text + TRANSPARENT_EXEC + "\n"
    return "".join(lines)


def write_desktop(path=None, source_text=None):
    path = path or desktop_path()
    contents = desktop_contents(source_text)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.read_text() == contents:
        return False
    path.write_text(contents)
    return True


def apply(cli, path):
    if not path.is_file():
        print(f"bb theme file is missing: {path}. Run make theme, then rerun.", file=sys.stderr)
        return 1
    result = subprocess.run([cli, "theme", "set", THEME], capture_output=True, text=True)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip() or f"exit {result.returncode}"
        print(f"bb theme set {THEME} failed: {detail}", file=sys.stderr)
        return result.returncode or 1
    print(f"bb now uses the {THEME} theme from {path}.")
    return 0


def main():
    cli = bb_cli()
    if cli is None:
        print("bb is not installed. Install bb yourself, then rerun make bb.", file=sys.stderr)
        return 1
    status = apply(cli, theme_path())
    if status:
        return status
    if write_desktop():
        print(f"Wrote {desktop_path()} with --transparent-window.")
    else:
        print("bb already launches with --transparent-window.")
    print("Restart bb to open a transparent window. Close it fully, then start it again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
