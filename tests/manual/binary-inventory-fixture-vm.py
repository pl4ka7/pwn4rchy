#!/usr/bin/env python3
"""Exercise binary inventory with the installed Nmap and a harmless PATH shadow."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

pwn = str(Path.home() / '.local/bin/pwn')


def inventory(env):
    result = subprocess.run([pwn, 'binaries', 'nmap', '--json'], env=env,
                            capture_output=True, text=True, check=True, timeout=20)
    return json.loads(result.stdout)


with tempfile.TemporaryDirectory(prefix='pwn-binary-inventory-') as name:
    directory = Path(name)
    env = os.environ.copy()
    env['PATH'] = '/usr/bin:/bin'
    normal = inventory(env)
    assert normal['resolved'] == '/usr/bin/nmap' and normal['command_in_package'] is True, normal
    assert {'/usr/bin/nmap', '/usr/bin/ncat', '/usr/bin/nping'} <= set(normal['executables']), normal
    shadow = directory / 'nmap'
    marker = directory / 'executed'
    shadow.write_text('#!/bin/sh\ntouch "' + str(marker) + '"\n')
    shadow.chmod(0o755)
    env['PATH'] = str(directory) + ':' + env['PATH']
    altered = inventory(env)
    assert altered['resolved'] == str(shadow) and altered['command_in_package'] is False, altered
    assert not marker.exists(), 'inventory unexpectedly executed the shadow'
    print('NMAP_PACKAGE_AND_PATH_SHADOW_INVENTORY_OK')
