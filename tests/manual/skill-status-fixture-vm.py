#!/usr/bin/env python3
"""Check skill copy comparison without changing the real VM user's home."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

project = Path.cwd()
with tempfile.TemporaryDirectory(prefix='pwn-skill-status-') as tmp:
    home = Path(tmp)/'home'
    home.mkdir()
    env={'HOME':str(home),'PATH':'/usr/bin:/bin','USER':os.environ.get('USER','omarchy'),
         'LANG':'C.UTF-8','OMARCHY_PATH':'/usr/share/omarchy','XDG_CONFIG_HOME':str(home/'.config'),
         'XDG_DATA_HOME':str(home/'.local/share'),'XDG_STATE_HOME':str(home/'.local/state')}
    installed=subprocess.run([str(project/'install.sh'),'--desktop-only'],env=env,cwd=project,
                             stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=60)
    if installed.returncode: print(installed.stdout,installed.stderr,sep='')
    assert installed.returncode == 0
    binary=str(home/'.local/bin/pwn')
    def statuses():
        proc=subprocess.run([binary,'skills','--json'],env=env,stdin=subprocess.DEVNULL,
                            capture_output=True,text=True,timeout=30)
        assert proc.returncode == 0, proc.stderr
        return {row['id']:row['status'] for row in json.loads(proc.stdout)}
    original=statuses()
    print('INITIAL',json.dumps(original),flush=True)
    assert len(original) == 7 and all(value == 'bundled files match' for value in original.values())
    modified=home/'.agents/skills/supply-chain-risk-auditor/scripts/collect.py'
    modified.write_bytes(modified.read_bytes()+b'\n# synthetic local change\n')
    before=modified.read_bytes()
    altered=statuses()
    print('AFTER_SYNTHETIC_EDIT',altered['supply-chain-risk-auditor'],flush=True)
    assert altered['supply-chain-risk-auditor'] == 'different' and modified.read_bytes() == before
    menu=(home/'.config/omarchy/extensions/omarchy-menu.jsonc').read_text()
    assert 'pwn4rchy.skills.status' in menu and 'Check skill copies' in menu
    print('SKILL_STATUS_MENU_AND_PRESERVATION_OK',flush=True)
