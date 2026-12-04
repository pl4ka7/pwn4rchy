#!/usr/bin/env python3
"""Exercise the extracted development artifact on a disposable Omarchy base."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

source = Path.cwd()
sys.path.insert(0, str(source / 'omarchy'))
from desktop import parse_menu

home = Path.home()
pwn = home / '.local/bin/pwn'
menu = home / '.config/omarchy/extensions/omarchy-menu.jsonc'
env = {**os.environ, 'LC_ALL': 'C', 'OMARCHY_PATH': '/usr/share/omarchy'}


def call(*args):
    result = subprocess.run([str(x) for x in args], env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, timeout=180)
    print('COMMAND', ' '.join(map(str, args[:3])), 'EXIT', result.returncode, flush=True)
    if result.returncode:
        print(result.stdout, result.stderr, flush=True)
    assert result.returncode == 0
    return result


def snapshot(path):
    if path.is_symlink():
        return ('link', os.readlink(path))
    if path.is_file():
        return ('file', path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
    return ('absent',)


assert not pwn.exists() and not pwn.is_symlink(), 'base VM already has pwn installed'
menu.parent.mkdir(parents=True, exist_ok=True)
original = menu.read_text() if menu.exists() else '{\n}\n'
assert 'personal-clean-fixture' not in parse_menu(original)
opening = original.find('{')
assert opening >= 0
insert = '\n  "personal-clean-fixture": {"label": "Keep me"}'
insert += ',' if parse_menu(original) else ''
menu.write_text(original[:opening + 1] + insert + original[opening + 1:])
assert parse_menu(menu.read_text())['personal-clean-fixture']['label'] == 'Keep me'
tracked = [menu, home / '.config/omarchy/shell.json', home / '.config/hypr/bindings.lua',
           home / '.bashrc', home / '.zshrc', pwn]
before = {path: snapshot(path) for path in tracked}

call('./install.sh', '--desktop-only', '--dry-run')
assert {path: snapshot(path) for path in tracked} == before
call('./install.sh', '--desktop-only')
rows = parse_menu(menu.read_text())
assert rows['personal-clean-fixture']['label'] == 'Keep me'
assert 'pwn4rchy.web-resources.cyberchef' in rows
assert 'pwn4rchy.network.listener' in rows
assert 'pwn4rchy.network.proxy-ca' in rows
catalog = json.loads(call(pwn, 'tools', '--catalog', '--json').stdout)
assert next(row for row in catalog if row['id'] == 'artex')['status'] in {'optional', 'ready'}
assert len(json.loads(call(pwn, 'skills', '--json').stdout)) == 7
assert 'Menu changes: 0' in call(pwn, 'menu-sync', '--dry-run').stdout
repeat = call('./install.sh', '--desktop-only', '--dry-run')
assert 'Desktop changes (0):' in repeat.stdout, repeat.stdout
call(pwn, 'rollback')
assert {path: snapshot(path) for path in tracked} == before
call('./install.sh', '--desktop-only')
assert pwn.is_file() and parse_menu(menu.read_text())['personal-clean-fixture']['label'] == 'Keep me'
print('CLEAN_ARTIFACT_INSTALL_REPEAT_ROLLBACK_REINSTALL_OK', flush=True)
