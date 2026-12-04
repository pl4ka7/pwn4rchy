#!/usr/bin/env python3
"""Verify rollback of the immediately preceding cross-version VM upgrade."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys

old_hash, new_hash = sys.argv[1:]
home = Path.home()
runtime = home / '.local/share/pwn4rchy/pwn.py'
pwn = home / '.local/bin/pwn'
menu = home / '.config/omarchy/extensions/omarchy-menu.jsonc'
record = home / '.local/state/pwn4rchy/selected-items.json'
protected = [record, home / '.config/omarchy/shell.json', home / '.config/hypr/bindings.lua']
def snapshot(path):
    return path.read_bytes() if path.is_file() else None
before = {path: snapshot(path) for path in protected}
assert hashlib.sha256(runtime.read_bytes()).hexdigest() == new_hash
assert 'personal-upgrade-fixture' in menu.read_text()
env = {**os.environ, 'LC_ALL':'C', 'OMARCHY_PATH':'/usr/share/omarchy'}
result = subprocess.run([str(pwn), 'rollback'], env=env, stdin=subprocess.DEVNULL,
                        capture_output=True, text=True, timeout=90)
assert result.returncode == 0, (result.stdout, result.stderr)
assert hashlib.sha256(runtime.read_bytes()).hexdigest() == old_hash
assert {path: snapshot(path) for path in protected} == before
assert 'personal-upgrade-fixture' in menu.read_text()
print('CROSS_VERSION_ROLLBACK_RESTORES_RUNTIME_AND_PRESERVES_PERSONAL_STATE_OK')
