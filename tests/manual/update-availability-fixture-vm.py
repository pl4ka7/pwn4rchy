#!/usr/bin/env python3
"""Exercise update status dispatch with an inert fake Omarchy command."""
import os
from pathlib import Path
import subprocess
import tempfile

pwn = str(Path.home() / '.local/bin/pwn')
with tempfile.TemporaryDirectory(prefix='pwn-update-fixture-') as tmp:
    binary = Path(tmp) / 'omarchy'
    binary.write_text('''#!/bin/sh
[ "$*" = "update available" ] || exit 98
case "$PWN_TEST_STATUS" in
 available) echo "omarchy fixture update"; exit 0 ;;
 current) echo "Omarchy is up to date"; exit 1 ;;
 failed) echo "synthetic failure" >&2; exit 2 ;;
esac
exit 99
''')
    binary.chmod(0o755)
    env = {**os.environ, 'PATH': tmp + ':' + os.environ['PATH']}
    for status, expected in [('available', 0), ('current', 0), ('failed', 1)]:
        proc = subprocess.run([pwn, 'update'], env={**env, 'PWN_TEST_STATUS': status},
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
        print('FIXTURE', status, 'EXIT', proc.returncode, flush=True)
        print(proc.stdout, proc.stderr, sep='', flush=True)
        assert proc.returncode == expected
        if status == 'failed':
            assert 'could not be checked' in proc.stderr and 'synthetic failure' in proc.stderr
        else:
            assert 'does not verify all system packages' in proc.stdout
    print('UPDATE_STATUS_FIXTURES_OK')
