#!/usr/bin/env python3
"""Serve one synthetic file over loopback in a disposable VM."""
import os
from pathlib import Path
import signal
import socket
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

pwn = str(Path.home() / '.local/bin/pwn')
opener = build_opener(ProxyHandler({}))
with tempfile.TemporaryDirectory(prefix='pwn share ') as name:
    root = Path(name)
    (root / 'fixture.txt').write_text('Pwn4rchy loopback fixture\n')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    process = subprocess.Popen([pwn, 'file-server', name, '--port', str(port)],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        deadline = time.monotonic() + 15
        while True:
            if process.poll() is not None:
                raise RuntimeError(f'file server exited: {process.returncode}')
            try:
                with opener.open(f'http://127.0.0.1:{port}/fixture.txt', timeout=1) as response:
                    assert response.read() == b'Pwn4rchy loopback fixture\n'
                break
            except URLError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.1)
    finally:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=10)
    rejected = subprocess.run([pwn, 'file-server', name, '--bind', '0.0.0.0', '--port', str(port)],
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
    assert rejected.returncode == 1 and 'interactive terminal' in rejected.stderr, rejected.stderr
    print('FILE_SERVER_LOOPBACK_AND_NONINTERACTIVE_REJECTION_OK', flush=True)
