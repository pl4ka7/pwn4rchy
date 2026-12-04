#!/usr/bin/env python3
"""Exercise the Ncat listener with a synthetic loopback client in a VM."""
from pathlib import Path
import socket
import subprocess
import sys
import time

pwn = str(Path.home() / '.local/bin/pwn')


def exercise(address, family):
    with socket.socket(family) as sock:
        sock.bind((address, 0))
        port = sock.getsockname()[1]
    listener = subprocess.Popen([pwn, 'listener', str(port), '--bind', address], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + 15
        while True:
            if listener.poll() is not None:
                raise RuntimeError(f'listener exited: {listener.returncode}')
            try:
                client = socket.create_connection((address, port), timeout=1)
                break
            except ConnectionRefusedError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.1)
        with client:
            client.sendall(b'Pwn4rchy listener fixture\n')
            client.shutdown(socket.SHUT_WR)
            output, _ = listener.communicate(input=b'', timeout=15)
        assert b'Pwn4rchy listener fixture' in output, output
        assert listener.returncode == 0, output
    finally:
        if listener.poll() is None:
            listener.kill()
            listener.wait(timeout=10)
    return port


port = exercise('127.0.0.1', socket.AF_INET)
try:
    with socket.socket(socket.AF_INET6) as check:
        check.bind(('::1', 0))
except OSError:
    print('LISTENER_IPV6_UNAVAILABLE', flush=True)
else:
    exercise('::1', socket.AF_INET6)
    print('LISTENER_IPV6_LOOPBACK_OK', flush=True)
rejected = subprocess.run([pwn, 'listener', str(port), '--bind', '0.0.0.0'],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
assert rejected.returncode == 1 and 'interactive terminal' in rejected.stderr, rejected.stderr
print('LISTENER_LOOPBACK_AND_NONINTERACTIVE_REJECTION_OK', flush=True)
sys.path.insert(0, str(Path.home() / '.local/share/pwn4rchy'))
from desktop import parse_menu
rows = parse_menu((Path.home() / '.config/omarchy/extensions/omarchy-menu.jsonc').read_text())
for variant, folder in [('linpeas', 'linux'), ('winpeas', 'windows')]:
    row = rows['pwn4rchy.training.serve-' + variant]
    assert row['when'] == 'test -d /usr/share/peass-ng/' + folder
print('PEASS_SHORTCUT_GUARDS_OK', flush=True)
