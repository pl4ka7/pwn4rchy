#!/usr/bin/env python3
"""Exercise the native menu sync in an isolated VM."""
import hashlib
import os
from pathlib import Path
import subprocess

pwn = str(Path.home() / '.local/bin/pwn')
menu = Path.home() / '.config/omarchy/extensions/omarchy-menu.jsonc'
env = {**os.environ, 'OMARCHY_PATH': '/usr/share/omarchy'}


def call(*args):
    result = subprocess.run([pwn, *args], env=env, text=True, capture_output=True, check=True, timeout=30)
    print('$ pwn', *args, '\n', result.stdout, sep=' ')
    return result.stdout


original = menu.read_text()
assert '"label": "Ncat"' in original
edited = original.replace('"label": "Ncat"', '"label": "Old Ncat"', 1)
edited = edited.replace('{\n', '{\n  "personal-fixture": {"label": "Kept"},\n', 1)
menu.write_text(edited)
before = menu.read_bytes()
assert 'Menu changes: 1' in call('menu-sync', '--dry-run')
assert menu.read_bytes() == before
call('menu-sync')
after = menu.read_bytes()
assert b'"personal-fixture": {"label": "Kept"}' in after
assert b'"label": "Ncat"' in after and b'"label": "Old Ncat"' not in after
assert 'Menu changes: 0' in call('menu-sync', '--dry-run')
call('rollback')
assert menu.read_bytes() == before
print('MENU_SYNC_PRESERVE_DRYRUN_ROLLBACK_OK', hashlib.sha256(after).hexdigest())
