#!/usr/bin/env python3
"""Exercise ARTEX integration without downloading or starting it, in a disposable VM."""
import json
from pathlib import Path
import subprocess
import sys

root = Path.cwd()
pwn = str(Path.home() / '.local/bin/pwn')
def call(cmd):
    p = subprocess.run(cmd, text=True, capture_output=True, timeout=90)
    assert p.returncode == 0, (cmd, p.stdout, p.stderr)
    return p.stdout

catalog = json.loads(call([pwn, 'tools', '--catalog', '--json']))
row = next(row for row in catalog if row['id'] == 'artex')
assert row['status'] in {'optional', 'ready'}, row
if row['status'] == 'optional':
    for cmd in ([pwn, 'install', 'artex', '--dry-run'], ['./install.sh', '--custom', 'artex', '--dry-run']):
        result = subprocess.run(cmd, text=True, capture_output=True, timeout=90)
        assert result.returncode == 0 and 'BaaRai v0.7.1' in result.stdout, (cmd, result.stdout, result.stderr)
sys.path.insert(0, str(Path.home() / '.local/share/pwn4rchy'))
import desktop
rows = desktop.parse_menu((Path.home() / '.config/omarchy/extensions/omarchy-menu.jsonc').read_text())
for action in ('install', 'status', 'start', 'open', 'stop', 'logs'):
    assert 'pwn4rchy.ai.artex.' + action in rows, action
print('ARTEX_MENU_AND_TRANSITION_PREFLIGHT_OK')
