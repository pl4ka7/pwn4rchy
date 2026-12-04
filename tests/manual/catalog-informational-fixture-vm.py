#!/usr/bin/env python3
"""Check three informational launcher paths without scans or hardware."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

pwn = str(Path.home() / '.local/bin/pwn')
cases = [('masscan', '--version', 'masscan'), ('hydra', '-h', 'hydra'), ('kismet', '--version', 'kismet')]
with tempfile.TemporaryDirectory(prefix='pwn-catalog-info-') as name:
    env = {**os.environ, 'HOME': name, 'PATH': '/usr/bin:/bin', 'LC_ALL': 'C',
           'XDG_CACHE_HOME': name + '/.cache', 'XDG_CONFIG_HOME': name + '/.config',
           'XDG_DATA_HOME': name + '/.local/share', 'XDG_STATE_HOME': name + '/.local/state'}
    results = []
    for tool, option, expected in cases:
        proc = subprocess.run([pwn, 'launch', tool, '--', option], env=env, text=True, errors='replace',
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30, check=False)
        output = proc.stdout[:3000]
        results.append({'id': tool, 'option': option, 'exit': proc.returncode, 'output': output})
    print(json.dumps(results, indent=2))
    for result, (_, _, expected) in zip(results, cases):
        tool, output, status = result['id'], result['output'].lower(), result['exit']
        assert expected in output and not output.startswith('pwn:'), result
        if tool == 'masscan':
            assert status in (0, 1) and 'masscan version' in output, result
        elif tool == 'hydra':
            assert status in (0, 255) and ('syntax:' in output or 'usage:' in output), result
        else:
            assert status in (0, 1) and re.search(r'kismet\s+\d{4}\.\d+', output), result
    print('CATALOG_INFORMATIONAL_OUTPUT_OBSERVED_OK')
