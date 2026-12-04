#!/usr/bin/env python3
"""Retry specific local-only CLI checks with program-specific options."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

pwn = str(Path.home() / '.local/bin/pwn')
cases = [('afl', '-h'), ('radare2', '-v'), ('masscan', '--version'), ('hydra', '-h'),
         ('kismet', '--version'), ('foremost', '-V'), ('sleuthkit', '-V'), ('scapy', '-h'),
         ('nikto', '-Version')]
with tempfile.TemporaryDirectory(prefix='pwn-retry-') as home:
    env = {**os.environ, 'HOME': home, 'PATH': '/usr/bin:/bin', 'LC_ALL': 'C',
           'XDG_CACHE_HOME': home + '/.cache', 'XDG_CONFIG_HOME': home + '/.config',
           'XDG_DATA_HOME': home + '/.local/share', 'XDG_STATE_HOME': home + '/.local/state'}
    result = []
    for name, flag in cases:
        try:
            run = subprocess.run([pwn, 'launch', name, '--', flag], env=env, text=True, errors='replace',
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20, check=False)
            result.append({'id': name, 'flag': flag, 'exit': run.returncode, 'output': run.stdout[:2000]})
        except subprocess.TimeoutExpired:
            result.append({'id': name, 'flag': flag, 'timeout': True})
    print(json.dumps(result, indent=2))
