#!/usr/bin/env python3
"""Check AFL++ instrumentation diagnostics in a disposable VM."""
import os
from pathlib import Path
import subprocess
import sys

home = Path.home()
pwn = home / '.local/bin/pwn'
result = subprocess.run([str(pwn), 'afl-check'], env={**os.environ, 'LC_ALL':'C'},
                        capture_output=True, text=True, timeout=90)
print('AFL_CHECK_EXIT', result.returncode)
print(result.stdout)
assert result.returncode == 1, (result.stdout, result.stderr)
assert 'Default instrumentation: failed' in result.stdout
assert 'Native instrumentation: compiled' in result.stdout
assert 'Compilation only' in result.stdout
sys.path.insert(0, str(home / '.local/share/pwn4rchy'))
import desktop
rows = desktop.parse_menu((home / '.config/omarchy/extensions/omarchy-menu.jsonc').read_text())
assert 'pwn4rchy.fuzzing.afl-check' in rows
print('AFL_CHECK_DIAGNOSTIC_AND_MENU_OK')
