#!/usr/bin/env python3
"""Exercise managed and personal widget upgrades in a disposable VM."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

source = Path(sys.argv[1])
home = Path.home()
pwn = str(home / '.local/bin/pwn')
env = {**os.environ, 'LC_ALL': 'C', 'OMARCHY_PATH': '/usr/share/omarchy'}
widget = home / '.config/omarchy/plugins/pwn4rchy.menu'
qml = widget / 'BarWidget.qml'
baseline = home / '.local/share/pwn4rchy/widget-baseline/BarWidget.qml'
shell = home / '.config/omarchy/shell.json'


def call(*args):
    result = subprocess.run([pwn, *args], env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, timeout=120)
    print('$ pwn', *args, 'exit', result.returncode, flush=True)
    if result.returncode:
        print(result.stdout, result.stderr, flush=True)
    assert result.returncode == 0
    return result.stdout


assert qml.read_bytes() == baseline.read_bytes(), 'fixture needs a recognized baseline'
shell_before = hashlib.sha256(shell.read_bytes()).hexdigest()
new_source = Path('/tmp/pwn-widget-new')
shutil.copytree(source, new_source)
new_qml = new_source / 'desktop/widget/BarWidget.qml'
new_qml.write_text(new_qml.read_text() + '\n// synthetic v2\n')
new_asset = new_source / 'desktop/widget/NewFixture.qml'
new_asset.write_text('// new widget resource fixture\n')
old = qml.read_bytes()
plan = call('upgrade', '--source', str(new_source), '--dry-run')
assert 'Desktop changes' in plan and qml.read_bytes() == old
call('upgrade', '--source', str(new_source))
assert qml.read_bytes() == new_qml.read_bytes() == baseline.read_bytes()
installed_asset = widget / 'NewFixture.qml'
assert installed_asset.read_bytes() == new_asset.read_bytes()
assert hashlib.sha256(shell.read_bytes()).hexdigest() == shell_before
installed_asset.unlink()
call('upgrade', '--source', str(new_source))
assert not installed_asset.exists(), 'user-removed resource was restored'
qml.write_text(qml.read_text() + '// personal edit\n')
personal = qml.read_bytes()
new_qml.write_text(new_qml.read_text() + '// synthetic v3\n')
out = call('upgrade', '--source', str(new_source))
assert 'Widget files preserved for review' in out
assert qml.read_bytes() == personal
assert hashlib.sha256(shell.read_bytes()).hexdigest() == shell_before
print('WIDGET_UPGRADE_AND_PERSONAL_PRESERVATION_OK', flush=True)
