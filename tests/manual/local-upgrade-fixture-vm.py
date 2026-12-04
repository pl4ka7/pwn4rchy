#!/usr/bin/env python3
"""Exercise cumulative profiles and local update in a disposable VM."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

source = Path.cwd()
home = Path.home()
pwn = str(home/'.local/bin/pwn')
env = {**os.environ, 'LC_ALL':'C'}
record = home/'.local/state/pwn4rchy/selected-items.json'
assert not record.exists() and not record.is_symlink(), 'Refusing to overwrite an existing selection record'
def run(*args, expected=0):
    p = subprocess.run(args, env=env, stdin=subprocess.DEVNULL, capture_output=True,text=True,timeout=60)
    print('COMMAND', ' '.join(args), 'EXIT', p.returncode, flush=True)
    if p.returncode != expected: print(p.stdout,p.stderr,sep='',flush=True)
    assert p.returncode == expected
    return p

first=run(pwn,'selections','--json')
assert json.loads(first.stdout) == {'recorded':False,'items':[]}
for profile in ('profile-network','profile-reverse'):
    run(pwn,'install',profile)
expected={'recorded':True,'items':['profile-network','profile-reverse']}
assert json.loads(run(pwn,'selections','--json').stdout) == expected
assert record.stat().st_mode & 0o777 == 0o600
paths=[home/'.config/omarchy/extensions/omarchy-menu.jsonc',home/'.config/omarchy/shell.json',
       home/'.config/hypr/bindings.lua']
def digests():
    return [hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None for path in paths]
before=digests()
plan=run(pwn,'upgrade','--source',str(source),'--dry-run')
assert 'profile-network' in plan.stdout and 'profile-reverse' in plan.stdout
assert 'Packages pending: none' in plan.stdout
assert digests()==before and json.loads(run(pwn,'selections','--json').stdout)==expected
run(pwn,'upgrade','--source',str(source))
assert digests()==before and json.loads(run(pwn,'selections','--json').stdout)==expected
print('CUMULATIVE_SELECTION_LOCAL_UPGRADE_OK',flush=True)
