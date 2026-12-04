#!/usr/bin/env python3
"""Exercise full selection record preflight in a disposable VM."""
import json
from pathlib import Path
import subprocess

home = Path.home()
record = home / '.local/state/pwn4rchy/selected-items.json'
menu = home / '.config/omarchy/extensions/omarchy-menu.jsonc'
record.parent.mkdir(parents=True, exist_ok=True)
assert not record.exists() and not record.is_symlink()
record.write_text(json.dumps({'version': 1, 'items': [f'old-{i:04d}' for i in range(1024)]}))
before = record.read_bytes()
menu_before = menu.read_bytes()
packages_before = subprocess.check_output(['pacman', '-Qq'])
for command in ([str(home / '.local/bin/pwn'), 'install', 'nmap'],
                [str(home / '.local/bin/pwn'), 'install', 'nmap', '--dry-run'],
                ['./install.sh', '--custom', 'nmap'],
                ['./install.sh', '--custom', 'nmap', '--dry-run']):
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert result.returncode != 0 and 'Too many recorded selections' in result.stdout + result.stderr, (command, result.returncode, result.stdout, result.stderr)
    assert record.read_bytes() == before and menu.read_bytes() == menu_before
    assert subprocess.check_output(['pacman', '-Qq']) == packages_before
    print('EXPECTED_REFUSAL', ' '.join(command), flush=True)
print('SELECTION_CAPACITY_PRESERVES_RECORD_MENU_PACKAGES_OK')
