#!/usr/bin/env python3
"""Exercise a temporary SSH tunnel and RFB handshake in a disposable VM."""
import os
from pathlib import Path
import pwd
import socket
import struct
import subprocess
import tempfile
import time

env = {**os.environ, 'LC_ALL': 'C', 'XDG_RUNTIME_DIR': f'/run/user/{os.getuid()}'}
env['DBUS_SESSION_BUS_ADDRESS'] = f"unix:path={env['XDG_RUNTIME_DIR']}/bus"
pwn = Path.home() / '.local/bin/pwn'
authorized = Path.home() / '.ssh/authorized_keys'
assert authorized.is_file() and not authorized.is_symlink()
original = authorized.read_bytes()
mode = authorized.stat().st_mode & 0o777
service = ['systemctl', '--user', 'is-active', '--quiet', 'pwn4rchy-remote-desktop.service']
socket_path = Path(env['XDG_RUNTIME_DIR']) / 'pwn4rchy-remote' / 'vnc.sock'

def command(*args):
    return subprocess.run(args, env=env, capture_output=True, text=True, timeout=30)

def read_exact(sock, size):
    result = b''
    while len(result) < size:
        chunk = sock.recv(size - len(result))
        if not chunk:
            raise EOFError('RFB connection ended early')
        result += chunk
    return result

assert command(*service).returncode != 0, 'service already active; fixture will not alter it'
assert not os.path.lexists(socket_path.parent), 'fixture will not alter an existing runtime directory'
with tempfile.TemporaryDirectory(prefix='pwn-ssh-tunnel-fixture-') as name:
    root = Path(name)
    key = root / 'id_ed25519'
    subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True, capture_output=True)
    test_key = key.with_suffix('.pub').read_bytes().strip()
    updated = original.rstrip(b'\n') + b'\n' + test_key + b'\n'
    tunnel = None
    attempted = False
    try:
        authorized.write_bytes(updated)
        os.chmod(authorized, mode)
        known = root / 'known_hosts'
        scan = command('ssh-keyscan', '-T', '5', '-t', 'ed25519', '127.0.0.1')
        assert scan.returncode == 0 and scan.stdout.strip(), scan.stderr
        known.write_text(scan.stdout)
        attempted = True
        result = command(str(pwn), 'remote', 'start')
        assert result.returncode == 0, (result.stdout, result.stderr)
        tunnel = subprocess.Popen(['ssh', '-N', '-T', '-i', str(key), '-o', 'IdentitiesOnly=yes',
                                   '-o', 'BatchMode=yes', '-o', 'ExitOnForwardFailure=yes',
                                   '-o', 'StrictHostKeyChecking=yes', '-o', f'UserKnownHostsFile={known}',
                                   '-L', f'127.0.0.1:15900:{socket_path}', f'{pwd.getpwuid(os.getuid()).pw_name}@127.0.0.1'],
                                  env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        deadline = time.monotonic() + 15
        while True:
            if tunnel.poll() is not None:
                raise RuntimeError(f'SSH tunnel failed: {tunnel.stderr.read().decode(errors="replace")}')
            try:
                sock = socket.create_connection(('127.0.0.1', 15900), timeout=1)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError('SSH tunnel did not become ready')
                time.sleep(0.1)
        with sock:
            banner = read_exact(sock, 12)
            assert banner == b'RFB 003.008\n', banner
            sock.sendall(banner)
            count = read_exact(sock, 1)[0]
            assert 1 in read_exact(sock, count)
            sock.sendall(b'\x01')
            assert read_exact(sock, 4) == b'\x00' * 4
            sock.sendall(b'\x01')
            header = read_exact(sock, 24)
            assert struct.unpack('!HH', header[:4])[0] > 0
            read_exact(sock, struct.unpack('!I', header[20:24])[0])
        print('AUTHENTICATED_SSH_UNIX_TUNNEL_RFB_OK', flush=True)
    finally:
        if tunnel is not None:
            tunnel.terminate()
            tunnel.wait(timeout=10)
        if attempted:
            stopped = command(str(pwn), 'remote', 'stop')
            assert stopped.returncode == 0 and command(*service).returncode != 0, stopped.stderr
        if authorized.read_bytes() != updated:
            raise RuntimeError('authorized_keys changed during fixture; preserved for manual review')
        authorized.write_bytes(original)
        os.chmod(authorized, mode)
        assert authorized.read_bytes() == original
        print('FIXTURE_TUNNEL_SERVICE_AND_KEY_CLEANED_OK', flush=True)
