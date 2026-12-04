#!/usr/bin/env python3
"""Check mixed installation preflight in a disposable Omarchy VM."""
import hashlib
from pathlib import Path
import shlex
import subprocess

home = Path.home()
pwn = home / '.local/bin/pwn'
root = home / '.local/share/pwn4rchy/optional/artex/baarai'
record = home / '.local/state/pwn4rchy/selected-items.json'
menu = home / '.config/omarchy/extensions/omarchy-menu.jsonc'
assert not root.exists() and not root.is_symlink(), 'fixture destination already exists'
root.mkdir(parents=True)
personal = root / 'personal'
personal.write_text('fixture personal data')
def snapshot(path):
    return path.read_bytes() if path.exists() else None
before_record, before_menu = snapshot(record), snapshot(menu)
before_packages = subprocess.check_output(['/usr/bin/pacman', '-Qq'])
for dry_run in (True, False):
    args = [str(pwn), 'install', 'nmap', 'artex'] + (['--dry-run'] if dry_run else [])
    command = args if dry_run else ['script', '-qefc', shlex.join(args), '/dev/null']
    proc = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert proc.returncode != 0 and 'Existing or incomplete BaaRai files' in proc.stdout + proc.stderr, (proc.returncode, proc.stdout, proc.stderr)
    assert personal.read_text() == 'fixture personal data'
    assert snapshot(record) == before_record and snapshot(menu) == before_menu
    assert subprocess.check_output(['/usr/bin/pacman', '-Qq']) == before_packages
print('MIXED_INSTALL_CONFLICT_PRESERVES_PACKAGES_RECORD_MENU_AND_FILES_OK')
