#!/usr/bin/env python3
"""Probe Codex local skill discovery through its app-server, with no user credentials."""
import json
import os
from pathlib import Path
import selectors
import subprocess
import tempfile
import time

project = Path.cwd()
names = {'code-security-review', 'evidence-triage', 'ai-defense-evaluation',
         'sarif-parsing', 'supply-chain-risk-auditor', 'privacy-stealth', 'vulnerability-research'}
binary = os.environ['PWN_TEST_CODEX']
with tempfile.TemporaryDirectory(prefix='pwn-codex-discovery-') as tmp:
    home = Path(tmp)/'home'
    home.mkdir()
    work = home/'work'
    work.mkdir()
    codex_home = home/'.codex'
    codex_home.mkdir()
    env = {'HOME':str(home), 'PATH':'/usr/bin:/bin', 'LANG':'C.UTF-8', 'USER':os.environ.get('USER','omarchy'),
           'CODEX_HOME':str(codex_home), 'XDG_CONFIG_HOME':str(home/'.config'),
           'XDG_STATE_HOME':str(home/'.local/state'), 'XDG_DATA_HOME':str(home/'.local/share'),
           'OMARCHY_PATH':'/usr/share/omarchy'}
    install = subprocess.run([str(project/'install.sh'), '--desktop-only'], env=env, cwd=project,
                             stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    if install.returncode:
        print(install.stdout, install.stderr, sep='')
    assert install.returncode == 0
    print('ISOLATED_DESKTOP_INSTALL_OK', flush=True)
    with tempfile.TemporaryFile(mode='w+') as errors:
        process = subprocess.Popen([binary, 'app-server'], env=env, cwd=work, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=errors, text=True, bufsize=1,
                                   start_new_session=True)
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ)
        def send(message):
            process.stdin.write(json.dumps(message)+'\n')
            process.stdin.flush()
        def response(request_id):
            deadline = time.monotonic()+25
            while time.monotonic() < deadline:
                if not selector.select(deadline-time.monotonic()):
                    break
                line = process.stdout.readline()
                if not line:
                    break
                message = json.loads(line)
                if message.get('id') == request_id:
                    if 'error' in message:
                        raise RuntimeError(str(message['error']))
                    return message['result']
            raise TimeoutError(f'No response for request {request_id}')
        try:
            send({'id':1, 'method':'initialize', 'params':{'clientInfo':{'name':'pwn-fixture','title':None,'version':'1'},'capabilities':None}})
            result = response(1)
            print('APP_SERVER_INITIALIZED', result.get('userAgent'), flush=True)
            send({'method':'initialized','params':{}})
            send({'id':2, 'method':'skills/list', 'params':{'cwds':[str(work)], 'forceReload':True}})
            result = response(2)
            entries = result['data']
            relevant = [skill for entry in entries for skill in entry['skills'] if skill['name'] in names]
            found = {item['name'] for item in relevant}
            paths = {item['name']: item['path'] for item in relevant}
            print('DISCOVERED_NAMES', sorted(found), flush=True)
            print('DISCOVERY_ERRORS', [err for entry in entries for err in entry['errors']], flush=True)
            assert found == names, sorted(names-found)
            for name in names:
                assert Path(paths[name]) == home/'.agents/skills'/name/'SKILL.md', paths[name]
            print('CODEX_SEVEN_USER_SKILLS_DISCOVERED', flush=True)
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            selector.close()
            errors.seek(0)
            log=errors.read()[-3000:]
            if log.strip():
                print('APP_SERVER_STDERR', log, flush=True)
