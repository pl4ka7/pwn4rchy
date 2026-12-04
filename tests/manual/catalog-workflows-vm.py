#!/usr/bin/env python3
"""Exercise local catalog workflows against synthetic VM-only fixtures."""
import json
import os
from pathlib import Path
import pty
import secrets
import select
import signal
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

PWN = str(Path.home() / '.local/bin/pwn')


class LocalHead(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *_args):
        pass


def run_case(name, values, env, timeout=30):
    process = subprocess.Popen([PWN, 'launch', name, *values], env=env, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        out, _ = process.communicate(timeout=timeout)
        return {'id': name, 'exit': process.returncode, 'output': out.decode(errors='replace')[:3000]}
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        out, _ = process.communicate()
        return {'id': name, 'timeout': True, 'output': out.decode(errors='replace')[:3000]}


def password_case(env):
    secret = secrets.token_urlsafe(24)
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(PWN, [PWN, 'launch', 'password-quality'], env)
    output = bytearray()
    sent = False
    try:
        for _ in range(120):
            ready, _, _ = select.select([fd], [], [], 0.25)
            if ready:
                try:
                    chunk = os.read(fd, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                output.extend(chunk)
                if not sent and b'Passphrase:' in output:
                    os.write(fd, (secret + '\n').encode())
                    sent = True
        else:
            os.kill(pid, signal.SIGKILL)
        _, status = os.waitpid(pid, 0)
    finally:
        os.close(fd)
    # Never emit the generated password even if terminal echo was unexpectedly enabled.
    clean = output.decode(errors='replace').replace(secret, '[redacted]')
    return {'id': 'password-quality', 'sent_synthetic': sent,
            'exit': os.waitstatus_to_exitcode(status), 'output': clean[:1000]}


with tempfile.TemporaryDirectory(prefix='pwn-workflows-') as tmp:
    root = Path(tmp)
    (root / 'home').mkdir()
    (root / 'config').mkdir()
    (root / 'config/Dockerfile').write_text('FROM scratch\n')
    (root / 'fixture.txt').write_text('Pwn4rchy harmless local test\n')
    (root / 'empty-memory.raw').write_bytes(bytes(4096))
    env = {**os.environ, 'HOME': str(root / 'home'), 'LC_ALL': 'C', 'PATH': '/usr/bin:/bin',
           'XDG_CACHE_HOME': str(root / 'home/.cache'), 'XDG_CONFIG_HOME': str(root / 'home/.config'),
           'XDG_DATA_HOME': str(root / 'home/.local/share'), 'XDG_STATE_HOME': str(root / 'home/.local/state')}
    server = HTTPServer(('127.0.0.1', 8765), LocalHead)
    thread = threading.Thread(target=server.handle_request, daemon=True)
    thread.start()
    cases = [('headers', []), ('binwalk', [str(root / 'fixture.txt')]),
             ('volatility', [str(root / 'empty-memory.raw')]), ('kerberos', []), ('iw', []),
             ('trivy', [str(root / 'config')]), ('podman', []), ('kubectl', []),
             ('journal', []), ('ollama', []), ('dns', ['invalid..example']), ('lynis', [])]
    results = [run_case(name, args, env, timeout=45 if name == 'lynis' else 25) for name, args in cases]
    server.server_close()
    results.append(password_case(env))
    print(json.dumps(results, indent=2))
