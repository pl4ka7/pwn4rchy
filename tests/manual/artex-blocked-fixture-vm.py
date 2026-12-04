#!/usr/bin/env python3
"""Check legacy ARTEX status using inert files under a temporary XDG data root."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

pwn = str(Path.home() / '.local/bin/pwn')
with tempfile.TemporaryDirectory(prefix='pwn-artex-status-') as tmp:
    data = Path(tmp) / 'data'
    legacy = data / 'pwn4rchy/optional/artex'
    (legacy / 'source').mkdir(parents=True)
    marker = legacy / 'installed-revision'
    marker.write_text('b054a35f6a011c159d7fdfc95dae35fc7fd800cd\n')
    (legacy / 'artex.env').write_text('synthetic fixture only\n')
    (legacy / 'compose.yml').write_text('synthetic fixture only\n')
    env = {**os.environ, 'XDG_DATA_HOME': str(data)}
    def run(*args):
        proc = subprocess.run([pwn, *args], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        print('COMMAND', ' '.join(args), 'EXIT', proc.returncode, flush=True)
        return proc
    listed = run('tools', '--catalog', '--json')
    assert listed.returncode == 0
    rows = json.loads(listed.stdout)
    row = next(item for item in rows if item['id'] == 'artex')
    print('ARTEX_STATUS', row['status'], flush=True)
    assert row['status'] == 'blocked'
    expected = sum(item['status'] == 'ready' for item in rows)
    doctor = run('doctor')
    line = next(line for line in doctor.stdout.splitlines() if line.startswith('Catalog: '))
    print('DOCTOR', line, flush=True)
    assert line == f'Catalog: {expected} ready / {len(rows)} total'
    rejected = run('artex', 'start')
    print('START_ERROR', rejected.stderr.strip(), flush=True)
    assert rejected.returncode == 1 and 'disabled pending security review' in rejected.stderr
    assert marker.read_text() == 'b054a35f6a011c159d7fdfc95dae35fc7fd800cd\n'
    print('SYNTHETIC_LEGACY_ARTEX_BLOCKED_OK')
