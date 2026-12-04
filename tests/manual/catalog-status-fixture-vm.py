#!/usr/bin/env python3
"""Exercise catalog statuses with a simulated package view and inert OpenRGB stub."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

pwn = str(Path.home() / '.local/bin/pwn')
with tempfile.TemporaryDirectory(prefix='pwn-status-fixture-') as tmp:
    root = Path(tmp)
    bindir = root / 'bin'
    bindir.mkdir()
    marker = root / 'executed'
    stub = bindir / 'openrgb'
    stub.write_text('#!/bin/sh\ntouch "' + str(marker) + '"\nexit 99\n')
    stub.chmod(0o755)
    pacman = bindir / 'pacman'
    pacman.write_text('''#!/bin/sh
if [ "$#" -eq 1 ] && [ "$1" = "-Qq" ]; then
 /usr/bin/pacman -Qq | /usr/bin/sed '/^openrgb$/d; /^nmap$/d; /^wayvnc$/d'
 echo openrgb
else
 echo 'Unexpected pacman operation' >&2
 exit 97
fi
''')
    pacman.chmod(0o755)
    env = {**os.environ, 'PATH':str(bindir)+':'+os.environ['PATH']}
    def run(*args):
        proc = subprocess.run([pwn, *args], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        print('COMMAND', ' '.join(args), 'EXIT', proc.returncode, flush=True)
        return proc
    listed = run('tools', '--catalog', '--json')
    assert listed.returncode == 0
    rows = json.loads(listed.stdout)
    statuses = {item['id']:item['status'] for item in rows}
    actual = {name:statuses[name] for name in ('nmap', 'wayvnc', 'openrgb', 'artex')}
    print('SYNTHETIC_STATUSES', json.dumps(actual), flush=True)
    assert {key: actual[key] for key in ('nmap', 'wayvnc', 'openrgb')} == {'nmap':'not installed', 'wayvnc':'optional', 'openrgb':'installed'}
    assert actual['artex'] in {'optional', 'ready'}
    doctor = run('doctor')
    print('DOCTOR_STDERR', doctor.stderr.strip(), flush=True)
    catalog = next(line for line in doctor.stdout.splitlines() if line.startswith('Catalog: '))
    print('DOCTOR', catalog, flush=True)
    assert catalog == f"Catalog: {sum(item['status'] == 'ready' for item in rows)} ready / {len(rows)} total"
    assert 'Install-only components:' in doctor.stdout
    refused = run('launch', 'openrgb')
    assert refused.returncode == 1 and 'Use pwn install openrgb' in refused.stderr
    assert not marker.exists()
    print('STATUS_FIXTURE_OK_NO_OPENRGB_EXECUTION', flush=True)
