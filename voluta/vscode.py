"""VS Code interface font through the Custom UI Style extension.

VS Code draws its workbench in `system-ui`, which its Chromium resolves to the
fontconfig sans-serif default; it ignores the GTK font and fontconfig aliases.
Custom UI Style (subframe7536.custom-ui-style) patches the installed workbench
with `custom-ui-style.font.sansSerif`, leaving the editor on `editor.fontFamily`.

The extension applies that patch on Reload and watches settings while a window
is open. It does not re-apply on startup, so rewriting settings.json is not
enough: a restart keeps the previous workbench CSS. After the first Reload,
Voluta also writes `--cus-sans` in the patched CSS, updates the matching
checksums, rewrites the webview rule that Markdown preview uses, rewrites the
workbench JavaScript stacks that notebooks use, and restarts a running editor
when that font changes.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time

from design import ui_font_stack

EXTENSION = "subframe7536.custom-ui-style"
KEY = "custom-ui-style.font.sansSerif"
WORKBENCH = "resources/app/out/vs/workbench/workbench.desktop.main.css"
# (command, settings directory under XDG_CONFIG_HOME, pacman package)
EDITORS = (
    ("code", "Code", "visual-studio-code-bin"),
    ("code-oss", "Code - OSS", "code"),
    ("codium", "VSCodium", "vscodium-bin"),
)
INSTALL_CANDIDATES = {
    "visual-studio-code-bin": (Path("/usr/share/code"), Path("/opt/visual-studio-code")),
    "code": (Path("/usr/lib/code"), Path("/usr/share/code")),
    "vscodium-bin": (Path("/usr/share/vscodium"), Path("/opt/vscodium"), Path("/usr/share/vscodium-bin")),
}
CSS_FILES = (
    "resources/app/out/vs/workbench/workbench.desktop.main.css",
    "resources/app/out/vs/sessions/sessions.desktop.main.css",
)
WEBVIEW = "resources/app/out/vs/workbench/contrib/webview/browser/pre/index.html"
JS_FILES = (
    "resources/app/out/vs/workbench/workbench.desktop.main.js",
    "resources/app/out/vs/sessions/sessions.desktop.main.js",
)
# Custom UI Style `ft()` replaces these stock stacks with the escaped custom sans.
STOCK_SANS = (
    '"Segoe WPC", "Segoe UI"',
    "-apple-system, BlinkMacSystemFont",
    'system-ui, "Ubuntu", "Droid Sans"',
)
PATTERN = re.compile(r'("custom-ui-style\.font\.sansSerif"\s*:\s*)"(?:[^"\\]|\\.)*"')
SANS_PATTERN = re.compile(r"(--cus-sans:\s*)[^;]+;")
WEBVIEW_SANS = re.compile(r"(\.github-markdown-body\{font-family:)(.*?)(!important\})")
JS_LINUX_SANS = re.compile(r":host-context\(\.linux\) \{ font-family: (.*?), sans-serif;")
MARKER = "/* Custom UI Style Start */"


def settings_files(config):
    return [config / directory / "User/settings.json" for _, directory, _ in EDITORS]


def font_value(design):
    return ui_font_stack(design)


def opted_in(text):
    return PATTERN.search(text) is not None


def set_font(text, value, insert=False):
    """Return settings text with the interface font set; JSON comments are kept.

    Without `insert`, settings that do not opt in (no key yet) are left alone.
    """
    encoded = json.dumps(value)
    if PATTERN.search(text):
        return PATTERN.sub(lambda m: m[1] + encoded, text, count=1)
    if not insert:
        return text
    if not text.strip():
        return "{\n  " + json.dumps(KEY) + ": " + encoded + ",\n}\n"
    brace = text.index("{")
    return text[:brace + 1] + "\n  " + json.dumps(KEY) + ": " + encoded + "," + text[brace + 1:]


def set_css_font(text, value):
    """Return Custom UI Style CSS with the sans-serif stack replaced."""
    if MARKER not in text or not SANS_PATTERN.search(text):
        return text
    return SANS_PATTERN.sub(lambda match: match.group(1) + value + ";", text, count=1)


def escape_webview_font(value):
    """Match Custom UI Style's webview escaping for a CSS font stack."""
    return value.replace("'", "\\'").replace('"', '\\"')


def set_webview_font(text, value):
    """Return webview HTML with the Markdown preview sans-serif stack replaced."""
    if not WEBVIEW_SANS.search(text):
        return text
    escaped = escape_webview_font(value)
    return WEBVIEW_SANS.sub(lambda match: match.group(1) + escaped + match.group(3), text, count=1)


def set_js_font(text, value):
    """Return workbench JavaScript with notebook sans-serif stacks replaced.

    Custom UI Style bakes the custom stack into `:host-context(.linux)` rules
    and does not rewrite them on a later settings change. Notebook markdown
    cells read those stacks, so the publisher replaces the current stack.
    Editor `font-family` values stay untouched.
    """
    escaped = escape_webview_font(value)
    updated = text
    for stock in STOCK_SANS:
        if stock in updated:
            updated = updated.replace(stock, escaped)
    match = JS_LINUX_SANS.search(updated)
    if match:
        current = match.group(1)
        if current and current != escaped:
            updated = updated.replace(current, escaped)
    return updated


def file_checksum(path):
    digest = hashlib.sha256(Path(path).read_bytes()).digest()
    return base64.b64encode(digest).decode().rstrip("=")


def install_root(package):
    """The editor's install directory, from pacman or a known fallback path."""
    listed = subprocess.run(["pacman", "-Qlq", package], capture_output=True, text=True)
    for line in listed.stdout.splitlines():
        if line.endswith(WORKBENCH):
            return Path(line[: -len(WORKBENCH)])
    for candidate in INSTALL_CANDIDATES.get(package, ()):
        if (candidate / WORKBENCH).is_file():
            return candidate
    return None


def _write(path, text):
    path = Path(path)
    temporary = path.with_name(path.name + ".voluta-tmp")
    temporary.write_text(text)
    temporary.replace(path)


def patch_install(root, value):
    """Write the UI font into an already patched install. Return True if files changed."""
    root = Path(root)
    changed_keys = []
    changed = False
    for relative in CSS_FILES:
        path = root / relative
        if not path.is_file():
            continue
        text = path.read_text()
        updated = set_css_font(text, value)
        if updated != text:
            _write(path, updated)
            changed_keys.append(relative.split("resources/app/out/", 1)[1])
    webview = root / WEBVIEW
    if webview.is_file():
        text = webview.read_text()
        updated = set_webview_font(text, value)
        if updated != text:
            _write(webview, updated)
            changed = True
    for relative in JS_FILES:
        path = root / relative
        if not path.is_file():
            continue
        text = path.read_text()
        updated = set_js_font(text, value)
        if updated != text:
            _write(path, updated)
            changed_keys.append(relative.split("resources/app/out/", 1)[1])
    if not changed_keys:
        return changed
    product = root / "resources/app/product.json"
    if product.is_file():
        text = product.read_text()
        updated = text
        app_out = root / "resources/app/out"
        for key in changed_keys:
            target = app_out / key
            if not target.is_file():
                continue
            digest = file_checksum(target)
            updated = re.sub(
                rf'("{re.escape(key)}"\s*:\s*")[^"]+(")',
                rf"\g<1>{digest}\2",
                updated,
                count=1,
            )
        if updated != text:
            _write(product, updated)
    return True


def running_mains(root):
    """PIDs of the editor main process for this install directory."""
    root = Path(root).resolve()
    found = []
    proc = Path("/proc")
    if not proc.is_dir():
        return found
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            exe = Path(os.readlink(entry / "exe")).resolve()
        except OSError:
            continue
        if root not in exe.parents and exe.parent != root:
            continue
        if exe.name not in {"code", "codium", "code-oss"}:
            continue
        try:
            raw = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        # Helpers keep --type= even after Electron rewrites the title string.
        if not raw or b"--type=" in raw:
            continue
        found.append(int(entry.name))
    return found


def _wait_until_stopped(root, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not running_mains(root):
            return True
        time.sleep(0.1)
    return not running_mains(root)


def reload_editor(command, root, timeout=45):
    """Restart a running editor so it loads the patched workbench files.

    Electron rewrites `/proc/pid/cmdline` into a single title string, so the
    original argv cannot be reused. The `code`/`codium` launcher restores the
    previous session.
    """
    mains = running_mains(root)
    if not mains:
        return False
    launcher = shutil.which(command)
    if not launcher:
        return False
    for pid in mains:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            return False
    if not _wait_until_stopped(root, timeout):
        for pid in running_mains(root):
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        if not _wait_until_stopped(root, 5):
            return False
    subprocess.Popen(
        [launcher],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True


def sync_installs(config, value, reload=True):
    """Keep opted-in editors on the current UI font, including a live window."""
    changed = False
    config = Path(config)
    for command, directory, package in EDITORS:
        settings = config / directory / "User/settings.json"
        if not settings.is_file() or not opted_in(settings.read_text()):
            continue
        if not shutil.which(command) and install_root(package) is None:
            continue
        root = install_root(package)
        if root is None:
            continue
        try:
            patched = patch_install(root, value)
        except OSError:
            continue
        if patched:
            changed = True
            if reload:
                try:
                    reload_editor(command, root)
                except OSError:
                    pass
    return changed
