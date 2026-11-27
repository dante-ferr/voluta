"""Read-only checks of a Brave profile, plus the optional managed-policy file.

Brave keeps appearance and extension state in the profile's `Preferences` JSON.
Voluta only reads a few keys from it and never writes to it; Brave rewrites the
file on exit, so edits from outside would be lost or corrupt the profile.
"""
import json
import os
from pathlib import Path

POLICY_NAME = 'voluta.json'
POLICY_DIRECTORY = Path('/etc/brave/policies/managed')
# Chromium location code for extensions loaded with "Load unpacked".
UNPACKED = 4
GTK_THEME = 1


def user_data_directory(config=None):
    config = config or Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config'))
    return config / 'BraveSoftware/Brave-Browser'


def read_preferences(profile):
    try:
        return json.loads((profile / 'Preferences').read_text())
    except (OSError, ValueError):
        return None


def _get(data, dotted, default=None):
    for key in dotted.split('.'):
        if not isinstance(data, dict) or key not in data:
            return default
        data = data[key]
    return data


def unpacked_extensions(preferences):
    """Map resolved unpacked-extension directory to whether Brave has it enabled."""
    found = {}
    for entry in (_get(preferences, 'extensions.settings') or {}).values():
        if not isinstance(entry, dict) or entry.get('location') != UNPACKED or not entry.get('path'):
            continue
        enabled = entry.get('state', 1) != 0 and not entry.get('disable_reasons')
        found[str(Path(entry['path']).expanduser())] = enabled
    return found


def profile_report(profile, gallery, prismwing=None):
    """Return checks for one profile; each is ok, a note, or None when unknown."""
    preferences = read_preferences(profile)
    if preferences is None:
        return {'profile': str(profile), 'found': False, 'checks': []}
    loaded = unpacked_extensions(preferences)

    def extension(name, path, required, hint):
        if path is None:
            return {'name': name, 'ok': None, 'note': hint}
        enabled = loaded.get(str(path))
        if enabled:
            return {'name': name, 'ok': True, 'note': ''}
        # The checkout's brave/<name> has no generated palette, so it looks loaded but is empty.
        source = next((p for p in loaded if p.endswith(f'/brave/{path.name}')), None)
        if source:
            return {'name': name, 'ok': False,
                    'note': f'{name} is loaded from the checkout ({source}), which has no palette. '
                            f'Remove it and Load unpacked from {path}.'}
        state = 'is loaded but disabled' if enabled is False else 'is not loaded'
        return {'name': name, 'ok': False if required else None, 'note': f'{name} {state}: {hint}'}

    checks = [
        {'name': 'GTK theme',
         'ok': _get(preferences, 'extensions.theme.system_theme') == GTK_THEME and not _get(preferences, 'extensions.theme.id'),
         'note': 'brave://settings/appearance: set the browser theme to GTK (an installed theme overrides it).'},
        {'name': 'Ultra dark theme off',
         'ok': not _get(preferences, 'brave.darker_mode', False),
         'note': 'Turn off Ultra dark theme (Darker theme); it brightens very dark Wallust backgrounds.'},
        {'name': 'Vertical tabs',
         'ok': True if _get(preferences, 'brave.tabs.vertical_tabs_enabled') else None,
         'note': 'Optional: Voluta is styled for the vertical tab sidebar; enable it in brave://settings/appearance.'},
        extension('Gallery', gallery, True, f'brave://extensions > Load unpacked > {gallery}'),
    ]
    if prismwing is not None:
        checks.append(extension('Prismwing', prismwing, False, f'optional: Load unpacked > {prismwing}'))
    return {'profile': str(profile), 'found': True, 'checks': checks}


def policy_document(root):
    return json.loads((root / 'brave/policies' / POLICY_NAME).read_text())


def policy_status(root, directory=POLICY_DIRECTORY):
    """'applied' when the installed file matches the checkout, else 'absent'/'differs'."""
    installed = directory / POLICY_NAME
    try:
        current = json.loads(installed.read_text())
    except (OSError, ValueError):
        return 'absent' if not installed.exists() else 'differs'
    return 'applied' if current == policy_document(root) else 'differs'
