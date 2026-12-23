"""Managed deployment, module activation, rollback and Arch dependency selection."""
import configparser
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import time

import brave_profile
import onboarding
from cli import ROOT, settings_initialized, atomic_write, host_layer_path, layer_path, migrate_directory, resolve, read

CONFIGS = ('hypr', 'waybar', 'kitty', 'rofi', 'wallust', 'fastfetch', 'swaync', 'music', 'session-menu', 'session-lock', 'walltag', 'wlogout', 'xdg-desktop-portal', 'gsimplecal')
# Theme sources and runtime support must remain siblings in the installed tree.
SOURCES = (*CONFIGS, 'voluta', 'bin', 'dolphin', 'kvantum', 'deps', 'sddm', 'integrations', 'brave', 'packaging', 'bb')
# walltag: default install from the Walltag pacman repo (deps/walltag.conf); VOLUTA_WALLTAG_FROM=src for cargo.
BASE_PACKAGES = ['hyprland', 'uwsm', 'hypridle', 'hyprlock', 'hyprsunset', 'waybar', 'gsimplecal', 'python', 'python-pillow', 'librsvg', 'json-glib', 'swaync', 'wlogout', 'kitty', 'rofi', 'quickshell', 'zsh', 'starship', 'wallust-git', 'swww', 'imagemagick', 'fastfetch', 'chafa', 'cliphist', 'wl-clipboard', 'wtype', 'grim', 'slurp', 'tesseract', 'tesseract-data-eng', 'playerctl', 'brightnessctl', 'btop', 'rofimoji', 'nwg-displays', 'jq', 'pipewire', 'wireplumber', 'ttf-jetbrains-mono', 'ttf-jetbrains-mono-nerd', 'ttf-firacode-nerd', 'make', 'gcc', 'pkgconf', 'gtk3', 'gtk4', 'libadwaita', 'xdg-utils', 'qt6ct', 'kvantum', 'breeze-icons', 'capitaine-cursors', 'dolphin', 'xdg-desktop-portal-hyprland', 'xdg-desktop-portal-gtk']
MODULE_PACKAGES = {'dolphin': 'deps/dolphin.txt', 'rgb': ['openrgb', 'python-hidapi'], 'browser': ['gsettings-desktop-schemas', 'xsettingsd'], 'karere': ['karere-custom-css'], 'obs': ['obs-cmd'], 'developer_shell': ['fzf', 'zsh-autosuggestions'], 'sddm': ['sddm'], 'session_restore': ['dbus'], 'rice_switch': []}
# External theme consumers: Wallust always writes files. Limusic stays user-installed;
# Karere theming of WhatsApp Web needs the karere feature (karere-custom-css).
THEME_ONLY_CONSUMERS = (
    {
        'name': 'limusic',
        'theme': 'limusic/matugen.css',
        'packages': ('limusic-bin', 'limusic'),
        'binaries': ('limusic-app', 'limusic'),
        'inactive_note': 'Theme file present; install Limusic (AUR: limusic-bin) and enable Matugen / Wallpaper palette. Voluta does not install this app.',
        'theme_missing_note': 'Limusic is installed but ~/.config/limusic/matugen.css is missing; run make theme or change the wallpaper.',
        'ready_note': 'Limusic is installed; enable Matugen / Wallpaper palette in the app if colors do not follow Wallust.',
    },
    {
        'name': 'karere',
        'theme': 'karere/custom.css',
        'packages': ('karere-custom-css', 'karere'),
        'binaries': ('karere',),
        'injector_packages': ('karere-custom-css',),
        'inactive_note': 'Theme file present; stock Karere ignores it. Run: voluta feature enable karere (installs karere-custom-css).',
        'theme_missing_note': 'Karere is installed but ~/.config/karere/custom.css is missing; run make theme or change the wallpaper.',
        'incomplete_note': 'Stock Karere is installed; it does not load custom.css. Run: voluta feature enable karere (replaces it with karere-custom-css).',
        'ready_note': 'karere-custom-css injects ~/.config/karere/custom.css while Karere is open.',
    },
    {
        'name': 'vesktop',
        'theme': 'vesktop/themes/voluta.theme.css',
        'packages': ('vesktop', 'vesktop-bin'),
        'binaries': ('vesktop',),
        'inactive_note': 'Theme file present; install Vesktop yourself. Voluta does not install this app.',
        'theme_missing_note': 'Vesktop is installed but ~/.config/vesktop/themes/voluta.theme.css is missing; close Vesktop and run make vesktop.',
        'ready_note': 'Vesktop is installed; if colors or transparency are missing, close Vesktop and run make vesktop.',
    },
    {
        'name': 'vscode',
        'theme': 'Code/User/settings.json',
        'packages': ('code', 'visual-studio-code-bin', 'vscodium', 'vscodium-bin', 'cursor-bin'),
        'binaries': ('code', 'code-oss', 'codium', 'cursor'),
        'extension': 'subframe7536.custom-ui-style',
        'extension_dirs': ('.vscode', '.vscode-oss', '.cursor'),
        'inactive_note': 'Theme file present; install VS Code yourself. Voluta does not install editors.',
        'theme_missing_note': 'VS Code is installed but ~/.config/Code/User/settings.json is missing; run make vscode.',
        'incomplete_note': 'The Custom UI Style extension (subframe7536.custom-ui-style) is not installed; run make vscode.',
        'ready_note': 'Custom UI Style applies the shared UI font; run Custom UI Style: Reload after make vscode.',
    },
    {
        'name': 'bb',
        'theme': '~/.bb/theme/voluta/theme.css',
        'packages': ('bb-desktop-bin', 'bb-desktop'),
        'binaries': ('bb',),
        'paths': ('~/.bb/bin/bb', '/opt/bb-desktop/bb'),
        'inactive_note': 'Theme file present; install bb yourself. Voluta does not install this app.',
        'theme_missing_note': 'bb is installed but ~/.bb/theme/voluta/theme.css is missing; run make bb.',
        'ready_note': 'bb is installed; if colors do not follow Wallust, run make bb.',
    },
)


def extension_installed(spec):
    """True when any VS Code-family editor has the spec's extension unpacked."""
    home = Path.home()
    return any(
        any((home / folder / 'extensions').glob(spec['extension'] + '-*'))
        for folder in spec['extension_dirs'])


def locations():
    home = Path.home()
    return (Path(os.environ.get('XDG_CONFIG_HOME', home / '.config')),
            Path(os.environ.get('XDG_DATA_HOME', home / '.local/share')) / 'voluta',
            Path(os.environ.get('XDG_STATE_HOME', home / '.local/state')) / 'voluta')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package_list(settings):
    packages = list(BASE_PACKAGES)
    for module, enabled in settings['features'].items():
        if not enabled:
            continue
        source = MODULE_PACKAGES.get(module, [])
        if isinstance(source, str):
            source = [line.strip() for line in (ROOT / source).read_text().splitlines() if line.strip() and not line.startswith('#')]
        packages.extend(source)
    return list(dict.fromkeys(packages))


def wallust_binary():
    # Match the wallpaper refresher's preference for the user's Cargo v4 build.
    candidates = [Path(os.environ.get('CARGO_HOME', Path.home() / '.cargo')) / 'bin/wallust', shutil.which('wallust')]
    for candidate in candidates:
        if not candidate or not os.access(candidate, os.X_OK):
            continue
        try:
            result = subprocess.run([str(candidate), '--version'], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result.returncode == 0 and result.stdout.startswith('wallust 4.'):
            return str(candidate)
    return None


WALLTAG_PACMAN_INCLUDE = 'Include = /etc/pacman.d/walltag'


def walltag_install_mode():
    return os.environ.get('VOLUTA_WALLTAG_FROM', 'pacman').strip().lower()


def walltag_binary():
    if package_installed('walltag'):
        usr = Path('/usr/bin/walltag')
        if usr.is_file() and os.access(usr, os.X_OK):
            return str(usr)
    candidates = [
        Path(os.environ.get('CARGO_HOME', Path.home() / '.cargo')) / 'bin/walltag',
        shutil.which('walltag'),
    ]
    for candidate in candidates:
        if candidate and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def walltag_source():
    """Checkout used to `cargo install` walltag when no package exists yet."""
    env = os.environ.get('VOLUTA_WALLTAG_SRC')
    if env:
        path = Path(env).expanduser()
        if (path / 'Cargo.toml').is_file():
            return path
    for path in (
        ROOT.parent / 'Code/projects/walltag',
        Path.home() / 'Code/projects/walltag',
        Path.home() / 'projects/walltag',
        Path.home() / 'src/walltag',
    ):
        if (path / 'Cargo.toml').is_file():
            return path
    return None


def walltag_pacman_repo_ready():
    repo_file = Path('/etc/pacman.d/walltag')
    pacman_conf = Path('/etc/pacman.conf')
    if not repo_file.is_file() or not pacman_conf.is_file():
        return False
    return WALLTAG_PACMAN_INCLUDE in pacman_conf.read_text()


def ensure_walltag_pacman_repo():
    src = ROOT / 'deps/walltag.conf'
    if not src.is_file():
        raise ValueError('missing Walltag pacman repo file: ' + str(src))
    sudo = [] if os.geteuid() == 0 else ['sudo']
    _run_visible([*sudo, 'install', '-Dm644', str(src), '/etc/pacman.d/walltag'])
    if walltag_pacman_repo_ready():
        return
    append = f'grep -qF {json.dumps(WALLTAG_PACMAN_INCLUDE)} /etc/pacman.conf || printf "%s\\n" {json.dumps(WALLTAG_PACMAN_INCLUDE)} >> /etc/pacman.conf'
    _run_visible([*sudo, 'sh', '-c', append])


def _remove_cargo_walltag():
    cargo_home = Path(os.environ.get('CARGO_HOME', Path.home() / '.cargo'))
    cargo_bin = cargo_home / 'bin/walltag'
    if not cargo_bin.exists():
        return
    cargo = shutil.which('cargo')
    if cargo:
        subprocess.run([cargo, 'uninstall', 'walltag'], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if cargo_bin.is_symlink() or cargo_bin.exists():
        cargo_bin.unlink(missing_ok=True)
    local_link = Path.home() / '.local/bin/walltag'
    if local_link.is_symlink() and local_link.resolve() == cargo_bin.resolve():
        local_link.unlink(missing_ok=True)


def _ensure_walltag_cargo(*, force=False):
    if not force and walltag_binary():
        return walltag_binary()
    source = walltag_source()
    cargo = shutil.which('cargo')
    if source is None or cargo is None:
        raise ValueError(
            'walltag is missing from PATH. Set VOLUTA_WALLTAG_SRC to a checkout, '
            'or use the default pacman repo (make deps).'
        )
    command = [cargo, 'install', '--path', str(source), '--locked']
    if force:
        command.append('--force')
    _run_visible(command)
    binary = walltag_binary()
    if not binary:
        raise ValueError('cargo install walltag finished but walltag is still missing from PATH')
    return binary


def _install_walltag_package():
    ensure_walltag_pacman_repo()
    sudo = [] if os.geteuid() == 0 else ['sudo']
    # Refresh the Walltag database after first repo setup.
    _run_visible([*sudo, 'pacman', '-Sy', '--noconfirm'])
    # Omit --needed so deps/update can pick up new releases from the Walltag repo.
    result = _run_visible([*sudo, 'pacman', '-S', '--noconfirm', 'walltag'])
    if result.returncode != 0:
        raise ValueError('pacman could not install walltag from the Walltag repo')
    _remove_cargo_walltag()
    binary = walltag_binary()
    if not binary:
        raise ValueError('walltag package installed but the binary is still missing from PATH')
    return binary


def ensure_walltag():
    mode = walltag_install_mode()
    if mode == 'src':
        return _ensure_walltag_cargo(force=not walltag_binary())
    if not shutil.which('pacman'):
        return _ensure_walltag_cargo()
    return _install_walltag_package()


def quickshell_works():
    binary = shutil.which('quickshell')
    if not binary:
        return False
    try:
        result = subprocess.run([binary, '--version'], capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def karere_overlay_current():
    """True when the installed karere-custom-css is at least the overlay's release.

    The overlay PKGBUILD carries local patches (such as translucent rendering),
    so an older install of the same package must be rebuilt, not skipped.
    """
    pkgbuild = ROOT / 'packaging/karere/PKGBUILD'
    try:
        text = pkgbuild.read_text()
        wanted = re.search(r'^pkgver=(\S+)', text, re.M).group(1) + '-' + re.search(r'^pkgrel=(\S+)', text, re.M).group(1)
        have = subprocess.run(['pacman', '-Q', 'karere-custom-css'], capture_output=True, text=True)
        if have.returncode:
            return False
        return subprocess.run(['vercmp', have.stdout.split()[1], wanted], capture_output=True, text=True).stdout.strip() in ('0', '1')
    except (OSError, AttributeError, IndexError):
        return True


def missing_packages(settings):
    wallust = wallust_binary()
    return [pkg for pkg in package_list(settings)
            if (not wallust if pkg == 'wallust-git' else
                not quickshell_works() if pkg == 'quickshell' else
                not karere_overlay_current() if pkg == 'karere-custom-css' else
                subprocess.run(['pacman', '-T', pkg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode)]


def package_installed(name):
    if not shutil.which('pacman'):
        return False
    return subprocess.run(['pacman', '-Q', name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def any_package_installed(names):
    return any(package_installed(name) for name in names)


def any_binary_present(names):
    return any(shutil.which(name) for name in names)


def consumer_theme_path(spec, config):
    raw = spec['theme']
    path = Path(raw).expanduser()
    if path.is_absolute() or raw.startswith('~'):
        return path
    root = config
    if spec.get('theme_root') == 'cache':
        root = Path(os.environ.get('XDG_CACHE_HOME', Path.home() / '.cache'))
    return Path(root) / raw


def consumer_app_installed(spec):
    if any_package_installed(spec['packages']) or any_binary_present(spec['binaries']):
        return True
    return any(Path(path).expanduser().exists() for path in spec.get('paths', ()))


def theme_only_consumer_status(spec, config, *, feature_enabled=False):
    theme_path = consumer_theme_path(spec, config)
    theme_present = theme_path.is_file()
    app_installed = consumer_app_installed(spec)
    injector_names = spec.get('injector_packages') or ()
    injector_installed = True if not injector_names else any_package_installed(injector_names)
    if spec.get('extension'):
        injector_installed = extension_installed(spec)
    if not app_installed:
        status = 'inactive'
        note = spec['inactive_note'] if theme_present else (
            f"{spec['name']}: optional theme-only consumer; install the app yourself if you want it themed."
        )
    elif not theme_present:
        status = 'theme_missing'
        note = spec['theme_missing_note']
    elif not injector_installed:
        status = 'incomplete'
        note = (
            f"features.{spec['name']} is enabled but {'/'.join(injector_names)} is missing; run: voluta deps"
            if feature_enabled and injector_names else spec['incomplete_note']
        )
    else:
        status = 'ready'
        note = spec.get('ready_note')
    report = {
        'name': spec['name'],
        'theme': str(theme_path),
        'theme_present': theme_present,
        'app_installed': app_installed,
        'status': status,
        'note': note,
    }
    if spec.get('extension'):
        report['extension_installed'] = injector_installed
    if injector_names:
        report['injector_installed'] = injector_installed
        report['injector_packages'] = list(injector_names)
    return report


def brave_report(features, config):
    """Read-only Brave status; None when the browser feature is off."""
    if not features.get('browser'):
        return None
    data = locations()[1].parent
    prismwing = Path(os.environ.get('PRISMWING_PROJECT_DIR', Path.home() / 'Code/projects/prismwing')) / 'extension'
    report = brave_profile.profile_report(
        brave_profile.user_data_directory(config) / 'Default',
        data / 'voluta/gallery', prismwing if prismwing.is_dir() else None)
    report['policy'] = brave_profile.policy_status(ROOT)
    return report


def login_screen_status(features, root=Path('/')):
    """Advisory state of the SDDM greeter: off, not installed, or active."""
    enabled = bool(features.get('sddm'))
    theme = root / 'usr/share/sddm/themes/voluta/Main.qml'
    dropin = root / 'etc/sddm.conf.d/zz-voluta.conf'
    if not theme.exists() or not dropin.exists():
        state = 'not_installed'
    elif enabled and _installed_stamp_differs():
        state = 'outdated'
    else:
        state = 'installed'
    return {'enabled': enabled, 'state': state}


def _installed_stamp_differs():
    try:
        manifest = load_manifest(locations()[2])
    except Exception:
        return False
    return bool(manifest.get('sddm_stamp')) and manifest.get('sddm_stamp') != sddm_stamp()


def doctor_report(settings, host, config=None):
    config = config or locations()[0]
    missing = missing_packages(settings) if shutil.which('pacman') else []
    features = settings.get('features') or {}
    consumers = [
        theme_only_consumer_status(spec, config, feature_enabled=bool(features.get(spec['name'])))
        for spec in THEME_ONLY_CONSUMERS
    ]
    notes = [item['note'] for item in consumers if item.get('note') and item['status'] != 'ready']
    if missing:
        notes.insert(0, 'Missing selected packages: ' + ', '.join(missing))
    quickshell_ok = quickshell_works()
    wallust = wallust_binary()
    walltag = walltag_binary()
    if not quickshell_ok and 'quickshell' not in missing:
        notes.insert(0, 'Quickshell is missing or cannot start; selector effects need a working quickshell.')
    if wallust is None and 'wallust-git' not in missing:
        notes.insert(0, 'Wallust v4 is missing; install wallust-git or put a v4 wallust on PATH.')
    if walltag is None:
        if walltag_install_mode() == 'src':
            source = walltag_source()
            if source is None:
                notes.insert(0, 'walltag is missing; set VOLUTA_WALLTAG_SRC or install from ~/Code/projects/walltag.')
            else:
                notes.insert(0, f'walltag is missing; run make deps (cargo install --path {source}).')
        else:
            notes.insert(0, 'walltag is missing; run make deps (pacman repo from deps/walltag.conf).')
    brave = brave_report(features, config)
    if brave and brave['policy'] == 'differs':
        notes.append('Brave managed policy differs from brave/policies/voluta.json; rerun make brave-policy.')
    login_screen = login_screen_status(features)
    if login_screen['state'] != 'installed':
        notes.append(LOGIN_SCREEN_NOTES[(login_screen['enabled'], login_screen['state'])])
    return {
        'host': host,
        'settings_valid': True,
        'login_screen': login_screen,
        'brave': brave,
        'missing_packages': missing,
        'wallust_v4': wallust is not None,
        'walltag': walltag is not None,
        'quickshell_ok': quickshell_ok,
        'kvm': os.access('/dev/kvm', os.R_OK | os.W_OK),
        'theme_only_consumers': consumers,
        'notes': notes,
    }


LOGIN_SCREEN_NOTES = {
    (False, 'not_installed'): 'The Voluta login screen is not installed (SDDM still uses its old theme); run `voluta feature enable sddm`.',
    (True, 'not_installed'): 'The sddm feature is enabled but the greeter theme is not installed; run `voluta system-setup sddm`.',
    (True, 'outdated'): 'The installed login screen is out of date; run `voluta system-setup sddm`.',
}


def _doctor_mark(ok):
    return 'ok' if ok else 'FAIL'


def format_doctor_report(report):
    status_labels = {
        'ready': 'ready',
        'inactive': 'inactive (optional)',
        'theme_missing': 'theme file missing',
        'incomplete': 'incomplete',
    }
    lines = [
        f"Voluta doctor — host {report['host']}",
        '',
        'Core',
        f"  settings          {_doctor_mark(report['settings_valid'])}",
        f"  Wallust v4        {_doctor_mark(report['wallust_v4'])}",
        f"  walltag           {_doctor_mark(report.get('walltag', False))}",
        f"  Quickshell        {_doctor_mark(report['quickshell_ok'])}",
        f"  KVM (/dev/kvm)    {'yes' if report['kvm'] else 'no'}",
    ]
    missing = report['missing_packages']
    if missing:
        lines.append(f"  packages          FAIL ({len(missing)} missing)")
        for name in missing:
            lines.append(f"    - {name}")
    else:
        lines.append('  packages          ok (selected deps present)')
    lines.extend(['', 'Optional themed apps'])
    for item in report['theme_only_consumers']:
        label = status_labels.get(item['status'], item['status'])
        lines.append(f"  {item['name']:<16} {label}")
        lines.append(f"    theme file      {'present' if item['theme_present'] else 'missing'} ({item['theme']})")
        lines.append(f"    app             {'installed' if item['app_installed'] else 'not installed'}")
        if 'injector_installed' in item:
            needed = ', '.join(item.get('injector_packages') or [])
            state = 'installed' if item['injector_installed'] else f'not installed ({needed})'
            lines.append(f"    CSS injector    {state}")
        if item.get('note') and item['status'] != 'ready':
            lines.append(f"    note            {item['note']}")
    login = report.get('login_screen')
    if login:
        label = {'installed': 'installed', 'outdated': 'out of date',
                 'not_installed': 'not installed'}[login['state']]
        lines.extend(['', 'Login screen (SDDM)',
                      f"  feature           {'enabled' if login['enabled'] else 'disabled'}",
                      f"  greeter theme     {label}"])
    brave = report.get('brave')
    if brave:
        lines.extend(['', 'Brave (read-only profile check)'])
        if not brave['found']:
            lines.append(f"  profile           not found ({brave['profile']}); start Brave once")
        for check in brave['checks']:
            mark = {True: 'ok', False: 'TODO', None: 'optional'}[check['ok']]
            lines.append(f"  {check['name']:<17} {mark}")
            if check['ok'] is not True and check['note']:
                lines.append(f"    {check['note']}")
        policy = {'applied': 'applied', 'absent': 'not installed (optional: make brave-policy)',
                  'differs': 'differs from checkout (make brave-policy)'}[brave['policy']]
        lines.append(f"  managed policy    {policy}")
    notes = [note for note in report.get('notes', []) if note]
    if notes:
        lines.extend(['', 'Notes'])
        for note in notes:
            lines.append(f"  - {note}")
    healthy = (
        not report['missing_packages']
        and report['quickshell_ok']
        and report['wallust_v4']
        and report.get('walltag', False)
    )
    lines.extend(['', 'Result: ' + ('healthy' if healthy else 'needs attention')])
    return '\n'.join(lines) + '\n'


def _run_visible(command):
    # Ask for the password on the real terminal first. The install itself is
    # streamed below; capturing sudo's prompt makes the command look frozen.
    if command and command[0] == 'sudo':
        subprocess.run(['sudo', '-v'], check=True)
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines = []
    assert process.stdout is not None
    for line in process.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        lines.append(line)
    return subprocess.CompletedProcess(command, process.wait(), ''.join(lines), '')


def _install_packages(packages, *, force_quickshell=False, overwrite=False):
    if not packages:
        return
    # The AUR package fails to compile on rustc 1.94. Build the repo overlay,
    # which applies that fix, and install only after the package file exists.
    if packages == ['karere-custom-css']:
        script = ROOT / 'packaging/karere/install.sh'
        if not script.is_file():
            raise ValueError('missing Karere package script: ' + str(script))
        return _run_visible(['bash', str(script)])
    aur = [pkg for pkg in packages
           if subprocess.run(['pacman', '-Si', pkg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode]
    helper = shutil.which('paru') or shutil.which('yay')
    if aur and (not helper or os.geteuid() == 0):
        raise ValueError('Install an AUR helper (paru/yay) as your regular user for: '
                         + ', '.join(aur) + '. Or install these manually and rerun.')
    # Reinstall a broken renderer even when pacman considers its package current.
    # Prefer the official package when replacing a stale third-party provider.
    flags = ['--noconfirm']
    if not force_quickshell:
        flags.append('--needed')
    if overwrite:
        flags.extend(['--overwrite', '*'])
    command = ([helper, '-S', *flags, *packages] if aur and helper and os.geteuid() != 0
               else ['pacman', '-S', *flags, *packages])
    if command[0] == 'pacman' and os.geteuid() != 0:
        command.insert(0, 'sudo')
    return _run_visible(command)


def dependencies(settings):
    if not shutil.which('pacman'):
        raise ValueError('Arch Linux pacman is required')
    missing = missing_packages(settings)
    if not missing:
        return
    # Install one package at a time so an orphaned-file conflict on one name
    # cannot roll back siblings that were otherwise ready (e.g. cursors).
    failures = []
    for package in missing:
        result = _install_packages([package], force_quickshell=(package == 'quickshell'))
        if result.returncode == 0:
            continue
        combined = (result.stdout or '') + (result.stderr or '')
        if 'conflicting files' in combined and 'exists in filesystem' in combined:
            # Adopt unpackaged leftovers into the official package.
            retry = _install_packages([package], force_quickshell=(package == 'quickshell'), overwrite=True)
            if retry.returncode == 0:
                continue
            combined = (retry.stdout or '') + (retry.stderr or '')
            result = retry
        failures.append((package, combined.strip() or f'exit {result.returncode}'))
    if failures:
        detail = '; '.join(f'{name}: {error.splitlines()[-1] if error else "failed"}'
                           for name, error in failures)
        raise ValueError('Could not install: ' + detail)
    if 'quickshell' in missing and not quickshell_works():
        raise ValueError('Quickshell still cannot start after installation. Run quickshell --version and repair its Qt dependencies before retrying.')


def load_manifest(state):
    path = state / 'install.json'
    return json.loads(path.read_text()) if path.exists() else {'files': {}, 'links': {}, 'version': 1}


def backup(path, state):
    target = state / 'backups' / (str(time.time_ns()) + '-' + path.name)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(path), target)
    return str(target)


def link(path, source, manifest, state):
    source = source.absolute()
    key = str(path)
    if path.is_symlink() and path.resolve() == source.resolve():
        manifest['links'].setdefault(key, {'target': str(source), 'backup': None})
        return
    record = manifest['links'].get(key)
    old = record.get('backup') if record else None
    if path.exists() or path.is_symlink():
        old = backup(path, state)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(source, target_is_directory=source.is_dir())
    manifest['links'][key] = {'target': str(source), 'backup': old}


def ignored(path):
    return any(part in ('__pycache__', 'generated', 'wallust', '.git') for part in path.parts[1:]) or path.suffix in ('.pyc', '.so') or path.name in ('monitors.conf', 'workspaces.conf', 'current_styled.png', '01-Wallust.conf')


def write_managed(path, content, manifest, state, mode=None):
    key = str(path)
    previous = manifest['files'].get(key)
    if path.exists() and path.read_bytes() == content:
        manifest['files'][key] = digest(path)
        return
    # Preserve an application/user edit before replacing a managed default.
    if path.exists() and (previous is None or digest(path) != previous):
        saved = backup(path, state)
        manifest.setdefault('file_backups', {}).setdefault(key, saved)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.voluta-new')
    temporary.write_bytes(content)
    if mode is not None:
        temporary.chmod(mode)
    os.replace(temporary, path)
    manifest['files'][key] = digest(path)


def iter_managed_sources(root):
    for folder in SOURCES:
        source = root / folder
        if not source.exists():
            continue
        for path in source.rglob('*'):
            relative = path.relative_to(root)
            if path.is_file() and not path.is_symlink() and not ignored(relative):
                yield path, relative
    for name in ('zshrc', 'zprofile', 'starship.toml'):
        path = root / name
        if path.is_file() and not path.is_symlink():
            yield path, Path(name)


def _file_stat(path):
    try:
        st = path.stat()
    except OSError:
        return f'{path}:missing'
    return f'{path}:{st.st_size}:{st.st_mtime_ns}'


def checkout_status(root, current):
    """Return a source stamp and whether any deployed copy is missing.

    The stamp follows source size and mtime, so an unchanged checkout does not
    read every file. A missing deployed file still requests a copy.
    """
    rows = []
    missing = False
    for path, relative in iter_managed_sources(root):
        rows.append(f'{relative.as_posix()}:{_file_stat(path)}')
        if not (current / relative).is_file():
            missing = True
    rows.sort()
    return hashlib.sha256('\n'.join(rows).encode()).hexdigest(), missing


def publish_stamp(config, root, policy):
    """Identity of the palette, background policy, artwork, and publishers."""
    from surfaces import ASSETS, MUSIC_FRAME, NOTIFICATION_FRAME, SELECTOR_FRAME, SESSION_FRAME
    rows = [json.dumps(policy, sort_keys=True, separators=(',', ':'))]
    rows.append(_file_stat(config / 'hypr/wallust/colors-shell.sh'))
    assets = root / 'wallust/assets'
    for name in (*ASSETS, 'patera.svg'):
        rows.append(_file_stat(assets / name))
    for relative in (SELECTOR_FRAME, NOTIFICATION_FRAME, MUSIC_FRAME, SESSION_FRAME,
                     Path('voluta/surfaces.py'), Path('voluta/theme.py'), Path('voluta/menus.py')):
        rows.append(_file_stat(root / relative))
    return hashlib.sha256('\n'.join(rows).encode()).hexdigest()


def sync_sources(current, manifest, state):
    expected = set()
    fixed_mode = {'zshrc', 'zprofile', 'starship.toml'}
    for path, relative in iter_managed_sources(ROOT):
        destination = current / relative
        expected.add(str(destination))
        mode = 0o644 if relative.as_posix() in fixed_mode else path.stat().st_mode & 0o777
        write_managed(destination, path.read_bytes(), manifest, state, mode)
    # Stale managed files are removed only if unchanged; preserve later edits.
    for name in list(manifest['files']):
        path = Path(name)
        if path.is_relative_to(current) and name not in expected:
            if path.exists():
                backup(path, state) if digest(path) != manifest['files'][name] else path.unlink()
            del manifest['files'][name]


def render_environment(settings, config, manifest, state):
    import shlex
    lines = ['# Generated by Voluta; edit companion environment settings instead.']
    for key, value in settings['environment'].items():
        lines.append(f'unset {key}' if value is None else f'export {key}={shlex.quote(value)}')
    write_managed(config / 'voluta-login-env.sh', ('\n'.join(lines) + '\n').encode(), manifest, state, 0o600)
    # Cursor preferences share the environment's existing companion precedence.
    for version in ('gtk-3.0', 'gtk-4.0'):
        path = config / version / 'settings.ini'
        parser = configparser.ConfigParser(interpolation=None)
        if path.exists():
            parser.read(path)
        if not parser.has_section('Settings'):
            parser.add_section('Settings')
        for env, key in (('XCURSOR_THEME', 'gtk-cursor-theme-name'),
                         ('XCURSOR_SIZE', 'gtk-cursor-theme-size')):
            value = settings['environment'].get(env)
            if value is not None:
                parser.set('Settings', key, value)
        import io
        output = io.StringIO()
        parser.write(output)
        write_managed(path, output.getvalue().encode(), manifest, state)



def module_links(settings, current, manifest, state):
    home = Path.home()
    data = Path(os.environ.get('XDG_DATA_HOME', home / '.local/share'))
    desired = {}
    if settings['features']['dolphin']:
        desired[home / '.local/bin/dolphin'] = current / 'dolphin/launch.sh'
        desktop = Path('/usr/share/applications/org.kde.dolphin.desktop')
        if desktop.exists():
            content = desktop.read_text().replace('Exec=dolphin ', f'Exec={home}/.local/bin/dolphin ').replace('DBusActivatable=true', 'DBusActivatable=false')
            write_managed(data / 'applications/org.kde.dolphin.desktop', content.encode(), manifest, state)
    for path, source in desired.items():
        link(path, source, manifest, state)
    wrapper = str(home / '.local/bin/dolphin')
    if wrapper not in map(str, desired) and wrapper in manifest['links']:
        record = manifest['links'].pop(wrapper)
        path = Path(wrapper)
        if path.is_symlink() and str(path.readlink()) == record['target']:
            path.unlink()
            if record['backup']:
                shutil.move(record['backup'], path)
    desktop = data / 'applications/org.kde.dolphin.desktop'
    if not settings['features']['dolphin'] and str(desktop) in manifest['files']:
        if desktop.exists() and digest(desktop) == manifest['files'][str(desktop)]:
            desktop.unlink()
        del manifest['files'][str(desktop)]


def _install(directory, host, skip_deps=False, dry_run=False):
    migrated = migrate_directory(directory)
    settings, initialized = resolve(directory, host)
    if not initialized:
        raise ValueError('initialize settings or attach a companion before installation')
    release = Path('/etc/os-release').read_text()
    if '\nID=arch\n' not in '\n' + release:
        raise ValueError('Voluta officially supports Arch Linux only')
    if dry_run:
        print(json.dumps({'config': str(locations()[0]), 'packages': package_list(settings), 'features': settings['features']}, indent=2))
        return
    if migrated:
        print('Migrated personal settings to TOML: ' + ', '.join(str(path) for path in migrated))
    config, data, state = locations()
    if (state / "rice.json").exists():
        raise ValueError("return to Voluta with rice-switch before updating managed configuration")
    current = data / 'current'
    manifest = load_manifest(state)
    # Running inside the deployment must not copy that tree onto itself.
    # The command entry point re-executes the recorded checkout before this.
    # An unchanged checkout keeps its deployed mtimes, so Waybar's makefile
    # does not rebuild the shim just because the files were copied again.
    if ROOT.resolve() != current.resolve():
        stamp, missing = checkout_status(ROOT, current)
        if missing or stamp != manifest.get('source_stamp'):
            sync_sources(current, manifest, state)
            stamp, missing = checkout_status(ROOT, current)
        if missing:
            manifest.pop('source_stamp', None)
        else:
            manifest['source_stamp'] = stamp
    # Quickshell confines local QML imports to each entrypoint's directory.
    # Both consumers link the one shared effect source into that import root.
    for consumer in ('rofi', 'swaync', 'music', 'session-menu'):
        link(current / consumer / 'effects', current / 'wallust/effects', manifest, state)
    # SDDM's test mode and the installed theme read the lock's card sources.
    link(current / 'sddm/card', current / 'session-lock/card', manifest, state)
    for local_name in ('monitors.conf', 'workspaces.conf'):
        previous = config / 'hypr' / local_name
        destination = current / 'hypr' / local_name
        if previous.is_file() and previous.resolve() != destination.resolve():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(previous, destination)
    for name in CONFIGS:
        previous_generated = config / name / 'wallust'
        destination_generated = current / name / 'wallust'
        if previous_generated.is_dir() and previous_generated.resolve() != destination_generated.resolve():
            shutil.copytree(previous_generated, destination_generated, dirs_exist_ok=True)
        if name != 'walltag':
            link(config / name, current / name, manifest, state)
    # Scope the low-latency GTK renderer to SwayNC, including D-Bus activation.
    launcher = json.dumps(str(current / 'swaync/launch.sh').replace('%', '%%'), ensure_ascii=False)
    service = '[Service]\nExecStart=\nExecStart=/bin/sh ' + launcher + '\n'
    write_managed(config / 'systemd/user/swaync.service.d/10-voluta.conf', service.encode(), manifest, state)
    # Walltag's GUI owns its preferences. Update only the integration hooks.
    path = config / 'walltag/config.json'
    if (config / 'walltag').is_symlink():
        old = backup(config / 'walltag', state)
        shutil.copytree(Path(old).resolve(), config / 'walltag', symlinks=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError:
            data = {}
    if not isinstance(data, dict):
        data = {}
    data['post_command'] = f'bash "{config}/hypr/UserScripts/combined_wallust.sh" "$wallpaper"'
    shared_layer = layer_path(directory, 'settings')
    host_layer = host_layer_path(directory, host)
    explicit_paths = {
        **(read(shared_layer).get('paths', {}) if shared_layer else {}),
        **(read(host_layer).get('paths', {}) if host_layer else {}),
    }
    if 'wallpapers' in explicit_paths or 'wallpaper_root' not in data:
        data['wallpaper_root'] = settings['paths']['wallpapers']
    if 'backend' not in data:
        data['backend'] = 'awww'
    walltag_css = config / 'walltag/wallust/colors-walltag.css'
    if not data.get('custom_css'):
        data['custom_css'] = str(walltag_css)
    write_managed(path, (json.dumps(data, indent=2) + '\n').encode(), manifest, state)
    for name in ('zshrc', 'zprofile'):
        link(Path.home() / ('.' + name), current / name, manifest, state)
    link(config / 'starship.toml', current / 'starship.toml', manifest, state)
    link(Path.home() / '.local/bin/voluta', current / 'bin/voluta', manifest, state)
    # bb appends ~/.bb/AGENTS.md to every thread's system prompt. Skip hosts
    # without bb so deployment does not create its data directory.
    if (Path.home() / '.bb').is_dir():
        link(Path.home() / '.bb/AGENTS.md', current / 'bb/AGENTS.md', manifest, state)
    render_environment(settings, config, manifest, state)
    module_links(settings, current, manifest, state)
    if ROOT.resolve() != current.resolve():
        manifest['source'] = str(ROOT)
    manifest['skip_deps'] = skip_deps
    atomic_write(state / 'install.json', manifest)
    # Packages, the Waybar shim and privileged modules run after the copy.
    # A failure here must not hide keybindings and modules already deployed.
    runtime_error = None
    try:
        if not skip_deps:
            dependencies(settings)
            ensure_walltag()
            subprocess.run(['make', '-C', str(current / 'waybar')], check=True)
            subprocess.run(['make', '-C', str(current / 'gsimplecal')], check=True)
            subprocess.run(['systemctl', '--user', 'daemon-reload'], check=False)
        palette = config / 'hypr/wallust/colors-shell.sh'
        if not skip_deps and not palette.exists():
            wallust = wallust_binary()
            if wallust is None:
                raise ValueError('Voluta requires Wallust v4; install wallust-git before proceeding')
            subprocess.run([wallust, '-q', '-s', '--no-hooks', '-C', str(config / 'wallust/wallust.toml'), '--templates-dir', str(current / 'wallust/templates'), 'cs', str(current / 'wallust/colorschemes/imperium.json')], check=True)
        if palette.exists():
            stamp = publish_stamp(config, ROOT, settings['appearance']['background'])
            if stamp != manifest.get('publish_stamp'):
                from theme import publish
                publish(config=config, directory=directory, host=host)
                manifest['publish_stamp'] = publish_stamp(config, ROOT, settings['appearance']['background'])
        activate_system_modules(settings, manifest, skip_deps)
        atomic_write(state / 'install.json', manifest)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        runtime_error = error
        atomic_write(state / 'install.json', manifest)
    if runtime_error is None:
        print('Voluta configuration deployed. Existing files are backed up under ' + str(state / 'backups'))
    else:
        print('Voluta configuration deployed, but setup did not finish.', file=sys.stderr)
    return runtime_error


def _reconcile_if_installed(directory, host):
    config, data, state = locations()
    if not (state / 'install.json').exists():
        return
    settings, _ = resolve(directory, host)
    manifest = load_manifest(state)
    if not manifest.get('skip_deps'):
        dependencies(settings)
    module_links(settings, data / 'current', manifest, state)
    render_environment(settings, config, manifest, state)
    activate_system_modules(settings, manifest, manifest.get('skip_deps', False))
    if (config / 'hypr/wallust/colors-shell.sh').exists():
        from surfaces import publish
        publish(config=config, directory=directory, host=host)
    atomic_write(state / 'install.json', manifest)


def sddm_stamp(root=ROOT):
    """Identity of what system setup copies into the installed greeter theme."""
    paths = [root / 'voluta/system_setup.py', root / 'sddm/Main.qml', root / 'sddm/metadata.desktop',
             *(root / 'session-lock/card').glob('*.qml'), *(root / 'session-lock/card').glob('*.js')]
    rows = sorted(f'{p.relative_to(root).as_posix()}:{digest(p)}' for p in paths)
    return hashlib.sha256('\n'.join(rows).encode()).hexdigest()


def sddm_setup_command():
    command = [sys.executable, str(ROOT / 'voluta/system_setup.py'), 'sddm',
               '--palette', str(locations()[0] / 'wallust/assets/generated/login')]
    return command if os.geteuid() == 0 else ['sudo', *command]


def refresh_greeter(manifest):
    """Reinstall an already active greeter theme whose files changed.

    A refused or unavailable sudo leaves the old theme working and the update
    successful; the next update asks again.
    """
    stamp = sddm_stamp()
    if manifest.get('sddm_stamp') == stamp:
        return
    print('The login screen theme changed; sudo is needed to install it.', flush=True)
    try:
        subprocess.run(sddm_setup_command(), check=True)
    except (OSError, subprocess.CalledProcessError):
        print('Login screen not updated; run `voluta system-setup sddm` when convenient.', file=sys.stderr)
        return
    manifest['sddm_stamp'] = stamp


def record_greeter(installed):
    state = locations()[2]
    if not (state / 'install.json').exists():
        return
    with deployment_lock():
        manifest = load_manifest(state)
        manifest.setdefault('system_modules', {})['sddm'] = installed
        if installed:
            manifest['sddm_stamp'] = sddm_stamp()
        else:
            manifest.pop('sddm_stamp', None)
        atomic_write(state / 'install.json', manifest)


def activate_system_modules(settings, manifest, skip_system):
    if skip_system:
        if (manifest.get('system_modules', {}).get('sddm') and settings['features']['sddm']
                and manifest.get('sddm_stamp') != sddm_stamp()):
            print('The installed login screen is out of date; run `voluta system-setup sddm`.')
        return
    active = manifest.setdefault('system_modules', {})
    selected = {
        'sddm': settings['features']['sddm'],
        'rgb': settings['features']['rgb'] and any(d.get('backend') == 'hyperx-mars' for d in settings['rgb'].get('devices', [])),
    }
    for name, wanted in selected.items():
        if active.get(name, False) == wanted:
            if name == 'sddm' and wanted:
                refresh_greeter(manifest)
            continue
        command = [sys.executable, str(ROOT / 'voluta/system_setup.py'), name]
        if not wanted:
            command.append('--disable')
        elif name == 'sddm':
            command.extend(['--palette', str(locations()[0] / 'wallust/assets/generated/login')])
        if os.geteuid() != 0:
            command.insert(0, 'sudo')
        subprocess.run(command, check=True)
        active[name] = wanted
        if name == 'sddm':
            if wanted:
                manifest['sddm_stamp'] = sddm_stamp()
            else:
                manifest.pop('sddm_stamp', None)


def _uninstall():
    _, _, state = locations()
    manifest = load_manifest(state)
    settings = {'features': {'sddm': False, 'rgb': False}, 'rgb': {'devices': []}}
    activate_system_modules(settings, manifest, False)
    for name, record in reversed(list(manifest['links'].items())):
        path = Path(name)
        if path.is_symlink() and str(path.readlink()) == record['target']:
            path.unlink()
            if record['backup'] and Path(record['backup']).exists():
                shutil.move(record['backup'], path)
    for name, saved in manifest.get('file_backups', {}).items():
        path = Path(name)
        if path.exists() and manifest['files'].get(name) == digest(path):
            path.unlink()
            if Path(saved).exists():
                shutil.move(saved, path)
    # Retain deployed files/backups: they may contain application state or edits.
    (state / 'install.json').unlink(missing_ok=True)
    print('Managed links removed and original links/files restored; settings and backups retained')


from contextlib import contextmanager
import fcntl

@contextmanager
def deployment_lock():
    state = locations()[2]
    state.mkdir(parents=True, exist_ok=True)
    with (state / 'deployment.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def refresh_session(force_frames=False):
    if not os.environ.get('HYPRLAND_INSTANCE_SIGNATURE') or not shutil.which('hyprctl'):
        return
    script = locations()[0] / 'hypr/scripts/Refresh.sh'
    env = {**os.environ, 'VOLUTA_REFRESH_SKIP_SYNC': '1'}
    # Install already published frames. Ask Refresh to filter them only when
    # that publish did not finish, and to reload the session either way.
    if force_frames:
        env['VOLUTA_REFRESH_FORCE_FRAMES'] = '1'
    if script.is_file():
        result = subprocess.run(['bash', str(script)], env=env, check=False)
        if result.returncode != 0:
            print('Voluta files are deployed, but the session refresh failed.', file=sys.stderr)
    else:
        subprocess.run(['hyprctl', 'reload'], check=False)


def template_stamp(current):
    """Identity of the deployed Wallust config, templates, and SVG sources."""
    root = current / 'wallust'
    paths = [root / 'wallust.toml', *(root / 'templates').glob('*'), *(root / 'assets').glob('*.svg')]
    rows = sorted(f'{p.relative_to(root).as_posix()}:{digest(p)}' for p in paths if p.is_file())
    return hashlib.sha256('\n'.join(rows).encode()).hexdigest()


def rerender_templates():
    """Render changed Wallust templates; publishing alone only patches old output.

    Runs outside the deployment lock, which the surface publisher takes itself.
    A failed render leaves the stamp unchanged so the next update retries.
    """
    config, data, state = locations()
    current = data / 'current'
    script = current / 'hypr/UserScripts/combined_wallust.sh'
    if not (config / 'hypr/wallust/colors-shell.sh').exists() or not script.is_file():
        return
    stamp = template_stamp(current)
    if stamp == load_manifest(state).get('template_stamp'):
        return
    env = {**os.environ, 'VOLUTA_RENDER_ONLY': '1'}
    if subprocess.run(['bash', str(script)], env=env, check=False).returncode != 0:
        print('Voluta templates changed but did not render; run make theme.', file=sys.stderr)
        return
    with deployment_lock():
        manifest = load_manifest(state)
        manifest['template_stamp'] = stamp
        atomic_write(state / 'install.json', manifest)


def install(directory, host, skip_deps=False, dry_run=False, no_session_refresh=False):
    if dry_run:
        return _install(directory, host, skip_deps, True)
    with deployment_lock():
        runtime_error = _install(directory, host, skip_deps, False)
    if runtime_error is None:
        rerender_templates()
    # Refresh after the lock is released. Frame filtering takes that same lock,
    # and only a deploy that failed before publish still needs it.
    if not no_session_refresh:
        refresh_session(force_frames=runtime_error is not None)
    if runtime_error:
        raise runtime_error


def reconcile_if_installed(directory, host):
    if not (locations()[2] / 'install.json').exists():
        return
    with deployment_lock():
        return _reconcile_if_installed(directory, host)


def uninstall():
    with deployment_lock():
        return _uninstall()


def switch_rice(directory, host):
    settings, _ = resolve(directory, host)
    if not settings['features']['rice_switch']:
        raise ValueError('enable the rice_switch feature first')
    config, _, state = locations()
    record = state / 'rice.json'
    if record.exists():
        previous = json.loads(record.read_text())
        for name, target in previous.items():
            path = Path(name)
            if path.is_symlink():
                path.unlink()
                path.symlink_to(target)
        record.unlink()
        print('Returned to Voluta; reload the compositor to apply')
        return
    target = Path(settings['paths'].get('other_rice', '')).expanduser()
    if not target.is_dir() or not str(settings['paths'].get('other_rice', '')):
        raise ValueError('set paths.other_rice to an existing rice checkout')
    previous = {}
    for name in CONFIGS:
        path = config / name
        source = target / name
        if not source.exists():
            source = target / 'config' / name
        if source.exists() and path.is_symlink():
            previous[str(path)] = str(path.readlink())
    if not previous:
        raise ValueError('no managed config symlinks can be switched')
    atomic_write(record, previous)
    for name in previous:
        path = Path(name)
        source = target / path.name
        if not source.exists():
            source = target / 'config' / path.name
        path.unlink()
        path.symlink_to(source.absolute())
    print('External rice selected; run voluta rice-switch again to return')


def dispatch(args, directory, host):
    try:
        if args.command in ('install', 'update'):
            current = locations()[1] / 'current'
            manifest = load_manifest(locations()[2])
            source = Path(manifest.get('source', str(ROOT)))
            if ROOT.resolve() == current.resolve() and source.resolve() != ROOT.resolve():
                command = [str(source / 'bin/voluta'), '--config-dir', str(directory), '--host', host, args.command]
                if args.skip_deps:
                    command.append('--skip-deps')
                if args.dry_run:
                    command.append('--dry-run')
                if args.no_session_refresh:
                    command.append('--no-session-refresh')
                if args.yes:
                    command.append('--yes')
                subprocess.run(command, check=True)
            else:
                if (args.command == 'install' and not args.dry_run
                        and not (locations()[2] / 'install.json').exists()
                        and settings_initialized(directory, host)
                        and onboarding.interactive(args.yes)):
                    onboarding.choose(directory, host)
                install(directory, host, args.skip_deps, args.dry_run, args.no_session_refresh)
        elif args.command == 'uninstall':
            uninstall()
        elif args.command == 'rice-switch':
            switch_rice(directory, host)
        elif args.command == 'system-setup':
            settings, _ = resolve(directory, host)
            if not args.disable and not settings['features'][args.module]:
                raise ValueError('enable the feature before system setup')
            command = [sys.executable, str(ROOT / 'voluta/system_setup.py'), args.module]
            if args.disable:
                command.append('--disable')
            if args.module == 'sddm' and not args.disable:
                command.extend(['--palette', str(locations()[0] / 'wallust/assets/generated/login')])
            if os.geteuid() != 0:
                command.insert(0, 'sudo')
            subprocess.run(command, check=True)
            if args.module == 'sddm':
                record_greeter(not args.disable)
        elif args.command == 'deps':
            settings, _ = resolve(directory, host)
            dependencies(settings)
            ensure_walltag()
            print('Voluta dependencies are ready.')
        elif args.command == 'doctor':
            settings, _ = resolve(directory, host)
            report = doctor_report(settings, host)
            sys.stdout.write(format_doctor_report(report))
            # Theme-only consumer notes are advisory; only selected deps fail the check.
            return int(
                bool(report['missing_packages'])
                or not report['quickshell_ok']
                or not report['wallust_v4']
                or not report.get('walltag', False)
            )
        elif args.command == 'rgb':
            from rgb import apply
            results = apply(directory, host, args.dry_run, args.force)
            return int(any(item["status"] == "unavailable" for item in results))
        elif args.command == 'apply':
            reconcile_if_installed(directory, host)
            from rgb import apply
            apply(directory, host)
            if os.environ.get('HYPRLAND_INSTANCE_SIGNATURE') and shutil.which('hyprctl'):
                subprocess.run(['hyprctl', 'reload'], check=True)
        return 0
    except subprocess.CalledProcessError as error:
        raise ValueError(f'command failed ({error.returncode}): {error.cmd[0]}') from error
