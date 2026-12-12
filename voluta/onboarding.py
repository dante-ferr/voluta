"""First-install feature picker.

The picker is derived from `cli.FEATURES` (name -> description) and the
effective defaults, so a new optional feature appears here by being registered
there; nothing in this module names a feature.
"""
import sys

from cli import FEATURES, atomic_write, host_layer_path, layer_path, read, resolve, write_layer_path


def pending_features(directory, host):
    """Registered features the user has not explicitly decided yet."""
    decided = set()
    for layer in (layer_path(directory, 'settings'), host_layer_path(directory, host)):
        decided.update((read(layer) or {}).get('features') or {})
    return [name for name in FEATURES if name not in decided]


def choose(directory, host, ask=input, out=sys.stdout):
    """Ask once per undecided feature; return and persist the explicit answers."""
    settings, _ = resolve(directory, host)
    names = pending_features(directory, host)
    if not names:
        return {}
    print('Choose optional features. Enter keeps the default; they can be changed later with `voluta feature`.', file=out)
    answers = {}
    for name in names:
        default = bool(settings['features'].get(name))
        reply = ask(f'  {name}: {FEATURES[name]}\n    enable? [{"Y/n" if default else "y/N"}] ').strip().lower()
        answers[name] = default if not reply else reply in ('y', 'yes')
    path = write_layer_path(directory, 'settings')
    data = read(path) or {'version': 1}
    data.setdefault('features', {}).update(answers)
    atomic_write(path, data)
    return answers


def interactive(assume_yes=False):
    return not assume_yes and sys.stdin.isatty() and sys.stdout.isatty()
