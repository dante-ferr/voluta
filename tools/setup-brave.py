#!/usr/bin/env python3
"""Optional Brave setup that Voluta never applies on its own.

  policy [--remove]   install or remove the managed policy (needs sudo)
  launcher            add a "Voluta Brave" desktop entry for the dedicated profile
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'voluta'))
import brave_profile


def policy(remove):
    target = brave_profile.POLICY_DIRECTORY / brave_profile.POLICY_NAME
    if remove:
        command = ['sudo', 'rm', '-f', str(target)]
    else:
        source = ROOT / 'brave/policies' / brave_profile.POLICY_NAME
        brave_profile.policy_document(ROOT)  # refuse to install malformed JSON
        command = ['sudo', 'install', '-Dm644', str(source), str(target)]
    print('Running:', ' '.join(command))
    if subprocess.run(command).returncode:
        return 1
    print('Policy removed.' if remove else 'Policy installed. Restart Brave; check brave://policy.')
    return 0


def launcher():
    data = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share'))
    script = data / 'voluta/current/brave/launch.sh'
    if not script.is_file():
        print(f'{script} is missing; run make update first.', file=sys.stderr)
        return 1
    entry = data / 'applications/voluta-brave.desktop'
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text(
        '[Desktop Entry]\nType=Application\nName=Voluta Brave\n'
        'Comment=Brave with Voluta Gallery and Prismwing preloaded\n'
        f'Exec={script} %U\nIcon=brave-desktop\nCategories=Network;WebBrowser;\n'
        'StartupWMClass=brave-browser\n'
    )
    print(f'Wrote {entry}')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('policy').add_argument('--remove', action='store_true')
    sub.add_parser('launcher')
    args = parser.parse_args()
    return policy(args.remove) if args.command == 'policy' else launcher()


if __name__ == '__main__':
    sys.exit(main())
