#!/usr/bin/env python3
"""Check both CUDA dry-run entry points in a VM without a usable NVIDIA GPU."""
import hashlib
import os
from pathlib import Path
import subprocess

root = Path.cwd()
pwn = str(Path.home() / '.local/bin/pwn')
env = {**os.environ, 'LC_ALL':'C'}
menu = Path.home() / '.config/omarchy/extensions/omarchy-menu.jsonc'
launcher = Path(pwn)
def fingerprints():
    packages = subprocess.run(['/usr/bin/pacman', '-Qq'], capture_output=True, check=True).stdout
    return tuple(hashlib.sha256(value).hexdigest() for value in (packages, menu.read_bytes(), launcher.read_bytes()))
before = fingerprints()
for args in ([str(root / 'install.sh'), '--custom', 'ollama-cuda', '--dry-run'],
             [pwn, 'install', 'ollama-cuda', '--dry-run']):
    proc = subprocess.run(args, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    print('COMMAND', ' '.join(args), 'EXIT', proc.returncode, flush=True)
    print(proc.stdout, proc.stderr, sep='', flush=True)
    assert proc.returncode == 1 and 'CUDA driver capability could not be verified' in proc.stderr
    assert fingerprints() == before
print('CUDA_DRY_RUN_REJECTED_WITH_UNCHANGED_OBSERVED_STATE')
