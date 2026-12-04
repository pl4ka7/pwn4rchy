#!/usr/bin/env python3
"""Exercise the installed adapted supply-chain collector with synthetic cache only."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

project = Path.cwd()
with tempfile.TemporaryDirectory(prefix='pwn-supply-offline-') as tmp:
    root = Path(tmp)
    home = root/'home'
    home.mkdir()
    env = {'HOME':str(home), 'PATH':'/usr/bin:/bin', 'USER':os.environ.get('USER','omarchy'),
           'LANG':'C.UTF-8', 'OMARCHY_PATH':'/usr/share/omarchy',
           'XDG_CONFIG_HOME':str(home/'.config'), 'XDG_DATA_HOME':str(home/'.local/share'),
           'XDG_STATE_HOME':str(home/'.local/state')}
    installed = subprocess.run([str(project/'install.sh'), '--desktop-only'], env=env, cwd=project,
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    if installed.returncode:
        print(installed.stdout, installed.stderr, sep='')
    assert installed.returncode == 0
    scripts = home/'.local/share/pwn4rchy/skills/supply-chain-risk-auditor/scripts'
    sys.path.insert(0, str(scripts))
    import sources
    target = root/'target'
    target.mkdir()
    (target/'package.json').write_text(json.dumps({'dependencies': {'fixture': '1.0.0'}}))
    cache = root/'cache'
    http = sources.Http(cache, offline=True)
    query = {'queries':[{'package':{'ecosystem':'npm','name':'fixture'},'version':'1.0.0'}]}
    for method, url, body, payload in [
        ('GET','https://registry.npmjs.org/fixture','',
         {'dist-tags':{'latest':'1.0.0'},'versions':{'1.0.0':{'dist':{}}},'maintainers':[{'name':'one'},{'name':'two'}]}),
        ('GET','https://api.npmjs.org/downloads/point/last-week/fixture','',{'downloads':12}),
        ('POST','https://api.osv.dev/v1/querybatch',json.dumps(query,sort_keys=True),{'results':[{}]})]:
        http._write_cache(http._path(method,url,body),payload,200)
    bindir = root/'bin'
    bindir.mkdir()
    marker = root/'helper-executed'
    for name in ('gh','pip-audit'):
        executable = bindir/name
        executable.write_text('#!/bin/sh\ntouch "'+str(marker)+'"\nexit 99\n')
        executable.chmod(0o755)
    env['PATH'] = str(bindir)+':/usr/bin:/bin'
    for mode in ([], ['--offline']):
        output = root/('explicit.json' if mode else 'default.json')
        run = subprocess.run(['/usr/bin/python3',str(scripts/'collect.py'),str(target),'--cache',str(cache),
                              '--json',str(output),*mode], env=env, stdin=subprocess.DEVNULL,
                             capture_output=True,text=True,timeout=30)
        print('MODE', mode or ['default'], 'EXIT',run.returncode, flush=True)
        if run.returncode:
            print(run.stdout,run.stderr,sep='',flush=True)
        assert run.returncode == 0
        artifact = json.loads(output.read_text())
        assert artifact['coverage']['total_dependencies'] == 1
        assert 'skipped in offline mode' in ' '.join(artifact['notes'])
        assert not marker.exists()
    print('INSTALLED_OFFLINE_CACHE_REPORT_NO_HELPER_EXECUTION_OK',flush=True)
