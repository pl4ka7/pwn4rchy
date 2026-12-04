#!/usr/bin/env python3
"""Exercise a real Ollama service with empty synthetic storage, no model downloads."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import urllib.error
import urllib.request

pwn = str(Path.home()/'.local/bin/pwn')
env = {**os.environ, 'LC_ALL':'C', 'OLLAMA_NO_CLOUD':'1'}
unit = 'pwn4rchy-ollama.service'
def cmd(*args, expected=0):
    p = subprocess.run(args, env=env, stdin=subprocess.DEVNULL, capture_output=True,text=True,timeout=45)
    print('COMMAND', ' '.join(args), 'EXIT', p.returncode, flush=True)
    print(p.stdout,p.stderr,sep='',flush=True)
    assert p.returncode == expected
    return p

active = subprocess.run(['systemctl','--user','is-active','--quiet',unit],env=env).returncode
assert active != 0, 'Refusing to disturb a running Pwn4rchy Ollama service'
try:
    urllib.request.urlopen('http://127.0.0.1:11434/api/version',timeout=1)
except (OSError, urllib.error.URLError):
    pass
else:
    raise SystemExit('Refusing to disturb an existing endpoint on 11434')
cmd('systemctl','--user','set-environment','OLLAMA_NO_CLOUD=1')
try:
    with tempfile.TemporaryDirectory(prefix='pwn-ollama-fixture-') as tmp:
        models = Path(tmp)/'model storage'
        models.mkdir()
        cmd(pwn,'ai','models-dir',str(models))
        cmd(pwn,'ai','start')
        pid=int(cmd('systemctl','--user','show',unit,'--value','--property=MainPID').stdout.strip())
        process_env = Path(f'/proc/{pid}/environ').read_bytes().split(b'\0')
        assert ('OLLAMA_MODELS='+str(models)).encode() in process_env
        assert b'OLLAMA_HOST=127.0.0.1:11434' in process_env
        listed=cmd(pwn,'ai','list')
        assert 'NAME' in listed.stdout and 'synthetic-does-not-exist' not in listed.stdout
        rejected=cmd(pwn,'ai','run','synthetic-does-not-exist:latest',expected=1)
        assert 'Model is unavailable locally' in rejected.stderr
        with urllib.request.urlopen('http://127.0.0.1:11434/api/tags',timeout=3) as response:
            entries=json.load(response).get('models',[])
        assert not entries, entries
        print('EMPTY_OLLAMA_SERVICE_CUSTOM_STORAGE_NO_DOWNLOAD_OK',flush=True)
finally:
    stop=subprocess.run([pwn,'ai','stop'],env=env,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=30)
    print('STOP_EXIT',stop.returncode,flush=True)
    subprocess.run(['systemctl','--user','unset-environment','OLLAMA_NO_CLOUD'],env=env,check=False)
    assert stop.returncode == 0
