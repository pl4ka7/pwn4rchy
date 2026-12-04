#!/usr/bin/env python3
"""Exercise a Vibe OpenAI-compatible provider with a synthetic loopback server."""
import http.server
import json
import os
import pathlib
import signal
import subprocess
import tempfile
import threading

TOKEN = 'synthetic-fixture-token'
seen = []

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        seen.append({'path': self.path, 'synthetic_authorization_ok': self.headers.get('Authorization') == 'Bearer ' + TOKEN, 'stream': body.get('stream')})
        chunks = [
            {'id':'fixture','object':'chat.completion.chunk','created':0,'model':'fixture-model','choices':[{'index':0,'delta':{'role':'assistant','content':'SYNTHETIC_REPLY_OK'},'finish_reason':None}]},
            {'id':'fixture','object':'chat.completion.chunk','created':0,'model':'fixture-model','choices':[{'index':0,'delta':{},'finish_reason':'stop'}]},
            {'id':'fixture','object':'chat.completion.chunk','created':0,'model':'fixture-model','choices':[],'usage':{'prompt_tokens':10,'completion_tokens':2,'total_tokens':12}},
        ]
        payload = ''.join('data: '+json.dumps(c)+'\n\n' for c in chunks) + 'data: [DONE]\n\n'
        data = payload.encode()
        self.send_response(200)
        self.send_header('Content-Type','text/event-stream')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
with tempfile.TemporaryDirectory(prefix='pwn-vibe-fixture-') as tmp:
    home = pathlib.Path(tmp)
    vibe_home = home / '.vibe'
    vibe_home.mkdir()
    (vibe_home / 'config.toml').write_text(f'''active_model = "fixture"
enable_telemetry = false
enable_update_checks = false
[[providers]]
name = "fixture"
api_base = "http://127.0.0.1:{server.server_port}/v1"
api_key_env_var = "PWN_SYNTHETIC_KEY"
api_style = "openai"
backend = "generic"
[[models]]
name = "fixture-model"
provider = "fixture"
alias = "fixture"
max_context_length = 32768
''')
    env = {'HOME':tmp, 'VIBE_HOME':str(vibe_home), 'PATH':'/usr/bin:/bin', 'USER':os.environ.get('USER','omarchy'), 'LANG':'C.UTF-8', 'PWN_SYNTHETIC_KEY':TOKEN, 'NO_PROXY':'127.0.0.1,localhost'}
    vibe = str(pathlib.Path.home() / '.local/bin/vibe')
    proc = subprocess.Popen([vibe, '-p', 'Return the fixture response.'], cwd=tmp, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=50)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
        print('TIMEOUT')
    print('VIBE_EXIT=', proc.returncode)
    print('REQUESTS=', json.dumps(seen))
    print('OUTPUT_BEGIN')
    print(out.replace(TOKEN, '[synthetic token]')[-5000:])
    print('OUTPUT_END')
    ok = proc.returncode == 0 and any(x['synthetic_authorization_ok'] and x['path'] == '/v1/chat/completions' for x in seen) and 'SYNTHETIC_REPLY_OK' in out
    print('SYNTHETIC_LOOPBACK_OK=', ok)
    server.shutdown()
    raise SystemExit(0 if ok else 1)
