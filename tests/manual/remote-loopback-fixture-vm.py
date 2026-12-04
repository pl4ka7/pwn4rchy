#!/usr/bin/env python3
"""Exercise WayVNC only in a disposable VM and clean up our service."""
import os
from pathlib import Path
import socket
import stat
import struct
import subprocess

pwn = Path.home() / '.local/bin/pwn'
env = {**os.environ, 'LC_ALL': 'C', 'XDG_RUNTIME_DIR': f'/run/user/{os.getuid()}'}
env['DBUS_SESSION_BUS_ADDRESS'] = f"unix:path={env['XDG_RUNTIME_DIR']}/bus"

def command(*args):
    return subprocess.run(args, env=env, capture_output=True, text=True, timeout=30)

service = ['systemctl', '--user', 'is-active', '--quiet', 'pwn4rchy-remote-desktop.service']
socket_path = Path(env['XDG_RUNTIME_DIR']) / 'pwn4rchy-remote' / 'vnc.sock'

def receive_exact(sock, size):
    result = b''
    while len(result) < size:
        part = sock.recv(size - len(result))
        if not part:
            raise EOFError('RFB connection ended before the requested bytes arrived')
        result += part
    return result

assert command(*service).returncode != 0, 'fixture will not touch an already running service'
assert not os.path.lexists(socket_path.parent), 'fixture will not alter an existing runtime directory'
attempted = False
try:
    attempted = True
    result = command(str(pwn), 'remote', 'start')
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert socket_path.is_socket() and socket_path.stat().st_uid == os.getuid()
    assert stat.S_IMODE(socket_path.stat().st_mode) & 0o077 == 0
    checker = 'import socket,sys; s=socket.socket(socket.AF_UNIX); s.connect(sys.argv[1])'
    denied = subprocess.run(['/usr/bin/sudo', '-n', '-u', 'nobody', '/usr/bin/python3', '-c', checker, str(socket_path)], capture_output=True, text=True, timeout=10)
    assert denied.returncode != 0 and 'PermissionError' in denied.stderr, (denied.returncode, denied.stderr)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(5)
        sock.connect(str(socket_path))
        banner = receive_exact(sock, 12)
        assert banner == b'RFB 003.008\n', banner
        sock.sendall(banner)
        count = receive_exact(sock, 1)[0]
        options = receive_exact(sock, count)
        assert 1 in options, options
        sock.sendall(b'\x01')  # No RFB authentication; the Unix socket supplies local access control.
        assert receive_exact(sock, 4) == b'\x00' * 4
        sock.sendall(b'\x01')  # Shared connection.
        server = receive_exact(sock, 24)
        width, height = struct.unpack('!HH', server[:4])
        bits_per_pixel = server[4]
        assert width and height and bits_per_pixel in (8, 16, 32), (width, height, bits_per_pixel)
        receive_exact(sock, struct.unpack('!I', server[20:24])[0])
        sock.sendall(struct.pack('!BBHi', 2, 0, 1, 0))  # Request raw encoding.
        sock.sendall(struct.pack('!BBHHHH', 3, 0, 0, 0, 1, 1))
        update = receive_exact(sock, 4)
        assert update[0] == 0 and struct.unpack('!H', update[2:])[0] > 0, update
        rect = receive_exact(sock, 12)
        x, y, w, h, encoding = struct.unpack('!HHHHi', rect)
        assert (x, y, w, h, encoding) == (0, 0, 1, 1, 0), (x, y, w, h, encoding)
        receive_exact(sock, bits_per_pixel // 8)
    print('REMOTE_RFB_FRAMEBUFFER_PIXEL_OK', flush=True)
    print('REMOTE_RFB_UNIX_OWNER_OK_OTHER_USER_DENIED', flush=True)
finally:
    if attempted:
        result = command(str(pwn), 'remote', 'stop')
        assert result.returncode == 0, (result.stdout, result.stderr)
        assert command(*service).returncode != 0
        print('REMOTE_FIXTURE_SERVICE_STOPPED_OK', flush=True)
