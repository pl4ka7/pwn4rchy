#!/usr/bin/env python3
"""Exercise a local upgrade from the archived earlier candidate in a VM."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

new_source = Path(sys.argv[1])
home = Path.home()
pwn = str(home / '.local/bin/pwn')
env = {**os.environ, 'LC_ALL': 'C', 'OMARCHY_PATH': '/usr/share/omarchy'}
menu = home / '.config/omarchy/extensions/omarchy-menu.jsonc'
preserved = [home / '.config/omarchy/shell.json', home / '.config/hypr/bindings.lua']


def call(*args):
    result = subprocess.run([pwn, *args], env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, timeout=90)
    print('$ pwn', *args, 'exit', result.returncode, flush=True)
    if result.returncode:
        print(result.stdout, result.stderr, flush=True)
    assert result.returncode == 0
    return result.stdout


def signatures():
    return [hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None for p in preserved]


call('install', 'profile-network', 'profile-reverse')
before = json.loads(call('selections', '--json'))
assert before['recorded'] and {'profile-network', 'profile-reverse'} <= set(before['items']), before
original = menu.read_text()
assert '"personal-upgrade-fixture"' not in original
menu.write_text(original.replace('{\n', '{\n  "personal-upgrade-fixture": {"label": "Keep me"},\n', 1))
menu_before = menu.read_bytes()
other_before = signatures()
dry = call('upgrade', '--source', str(new_source), '--dry-run')
assert 'Packages pending: none' in dry
assert menu.read_bytes() == menu_before and signatures() == other_before
call('upgrade', '--source', str(new_source))
assert signatures() == other_before
assert json.loads(call('selections', '--json')) == before
sys.path.insert(0, str(home / '.local/share/pwn4rchy'))
from desktop import parse_menu
rows = parse_menu(menu.read_text())
assert rows['personal-upgrade-fixture']['label'] == 'Keep me'
assert 'pwn4rchy.network.ncat' in rows
assert 'pwn4rchy.wireless.extra-aircrack.b' + 'airdecap-ng'.encode().hex() in rows
assert json.loads(call('binaries', 'nmap', '--json'))['command_in_package'] is True
print('CROSS_VERSION_SELECTION_MENU_BAR_BINDINGS_OK', flush=True)
