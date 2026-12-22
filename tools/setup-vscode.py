#!/usr/bin/env python3
"""Give VS Code's interface the Voluta UI font; the editor keeps its own font.

For each VS Code-family editor found, this installs Custom UI Style when it is
missing and adds `custom-ui-style.font.sansSerif` to the user settings.json
(comments kept, `.voluta-backup` copy kept). From then on the theme publisher
rewrites that key, the patched workbench CSS, the Markdown preview webview,
and the notebook JavaScript stacks on every font switch.

Custom UI Style patches the installed workbench, so the install directory must be
owned by the user. A pacman hook (sudo) restores that ownership after every
upgrade of the editor package.
"""
import getpass
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "voluta"))
from cli import config_home, hostname, resolve
from design import resolve_design
import vscode

HOOKS = Path("/etc/pacman.d/hooks")


def hook_text(package, root, user):
    return (
        "[Trigger]\nOperation = Install\nOperation = Upgrade\nType = Package\n"
        f"Target = {package}\n\n"
        "[Action]\n"
        f"Description = Letting {user} patch {package} with Custom UI Style (Voluta)\n"
        "When = PostTransaction\n"
        f"Exec = /usr/bin/chown -R {user} {root}\n"
    )


def own_install(package, root, user):
    hook = HOOKS / f"voluta-{package}-owner.hook"
    text = hook_text(package, root, user)
    if hook.is_file() and hook.read_text() == text and root.stat().st_uid == os.getuid():
        return True
    with tempfile.NamedTemporaryFile("w", suffix=".hook", delete=False) as handle:
        handle.write(text)
    try:
        for command in (["sudo", "install", "-Dm644", handle.name, str(hook)],
                        ["sudo", "chown", "-R", user, str(root)]):
            print("Running:", " ".join(command))
            if subprocess.run(command).returncode:
                return False
    finally:
        os.unlink(handle.name)
    return True


def ensure_extension(command):
    listed = subprocess.run([command, "--list-extensions"], capture_output=True, text=True)
    if listed.returncode == 0 and vscode.EXTENSION in listed.stdout.lower().split():
        return True
    print(f"{command}: installing {vscode.EXTENSION}")
    return subprocess.run([command, "--install-extension", vscode.EXTENSION]).returncode == 0


def opt_in(settings, value):
    text = settings.read_text() if settings.is_file() else ""
    updated = vscode.set_font(text, value, insert=True)
    if updated == text:
        return
    settings.parent.mkdir(parents=True, exist_ok=True)
    if settings.is_file():
        settings.with_suffix(".json.voluta-backup").write_text(text)
    temporary = settings.with_suffix(".json.tmp")
    temporary.write_text(updated)
    temporary.replace(settings.resolve() if settings.is_symlink() else settings)


def main():
    settings, _ = resolve(config_home(), hostname(None))
    value = vscode.font_value(resolve_design(settings.get("appearance", {})))
    config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    user = getpass.getuser()
    found = False
    failed = False
    for command, directory, package in vscode.EDITORS:
        if not shutil.which(command):
            continue
        found = True
        root = vscode.install_root(package)
        if root is None:
            print(f"{command}: package {package} is not installed; skipping.", file=sys.stderr)
            failed = True
            continue
        if not own_install(package, root, user):
            print(f"{command}: could not install the pacman hook for {root}.", file=sys.stderr)
            failed = True
            continue
        if not ensure_extension(command):
            print(f"{command}: could not install {vscode.EXTENSION}.", file=sys.stderr)
            failed = True
            continue
        opt_in(config / directory / "User/settings.json", value)
        vscode.patch_install(root, value)
        print(f"{command}: interface font {value}")
    if not found:
        print("No VS Code-family editor found. Voluta does not install editors.", file=sys.stderr)
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
