#!/usr/bin/env python3
"""Check a pre-existing, inert Strix command with a simulated pipx-free package view."""
import os
from pathlib import Path
import subprocess
import tempfile

pwn = str(Path.home() / '.local/bin/pwn')
with tempfile.TemporaryDirectory(prefix='pwn-strix-existing-') as tmp:
    root = Path(tmp)
    bindir = root / 'bin'
    bindir.mkdir()
    marker = root / 'strix-executed'
    strix = bindir / 'strix'
    strix.write_text('#!/bin/sh\ntouch "' + str(marker) + '"\nexit 99\n')
    strix.chmod(0o755)
    pacman = bindir / 'pacman'
    pacman.write_text('#!/bin/sh\nif [ "$#" -eq 1 ] && [ "$1" = "-Qq" ]; then\n /usr/bin/pacman -Qq | /usr/bin/sed "/^python-pipx$/d"\nelse\n echo "Unexpected pacman operation" >&2\n exit 97\nfi\n')
    pacman.chmod(0o755)
    before = strix.read_bytes()
    env = {**os.environ, 'PATH': str(bindir) + ':' + os.environ['PATH']}
    for args in (['install', 'strix', '--dry-run'], ['install', 'strix']):
        proc = subprocess.run([pwn, *args], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        print('COMMAND:', ' '.join(args), 'EXIT:', proc.returncode, flush=True)
        print(proc.stdout, proc.stderr, sep='', flush=True)
        assert proc.returncode == 0
        if '--dry-run' in args:
            assert 'Packages pending: none' in proc.stdout
        else:
            assert 'leaving the existing installation untouched' in proc.stdout
        assert not marker.exists() and strix.read_bytes() == before
    print('EXISTING_FAKE_STRIX_PRESERVED_WITH_SIMULATED_PIPX_ABSENCE')
