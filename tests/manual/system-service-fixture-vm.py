#!/usr/bin/env python3
"""Exercise system-service confirmation with a harmless VM-only systemd unit."""
import argparse
import errno
import os
import pty
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path.home() / '.local/share/pwn4rchy'))
import pwn

unit = '/etc/systemd/system/pwn-fixture.service'
env = {**os.environ, 'LC_ALL': 'C'}


def command(*args, check=True):
    return subprocess.run(args, env=env, capture_output=True, text=True, timeout=20, check=check)


def invoke(action, answer=None):
    pid, fd = pty.fork()
    if pid == 0:
        pwn.SYSTEM_SERVICES['fixture'] = ('Fixture', 'coreutils', 'pwn-fixture.service')
        code = pwn.system_service(argparse.Namespace(name='fixture', action=action))
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)
    output = b''
    deadline = time.monotonic() + 30
    answered = False
    try:
        while time.monotonic() < deadline:
            if not select.select([fd], [], [], 1)[0]:
                continue
            try:
                chunk = os.read(fd, 8192)
            except OSError as exc:
                if exc.errno == errno.EIO:
                    break
                raise
            if not chunk:
                break
            output += chunk
            if answer is not None and not answered and b'Type start to continue:' in output:
                os.write(fd, (answer + '\n').encode())
                answered = True
        else:
            os.kill(pid, 15)
            raise TimeoutError('service fixture timed out')
    finally:
        os.close(fd)
    _, status = os.waitpid(pid, 0)
    assert os.waitstatus_to_exitcode(status) == 0, output.decode(errors='replace')
    if answer is not None:
        assert answered, output.decode(errors='replace')
    print('FIXTURE', action, answer or '-', 'OK', flush=True)


with tempfile.TemporaryDirectory(prefix='pwn-system-service-') as name:
    fixture = Path(name) / 'pwn-fixture.service'
    fixture.write_text('[Unit]\nDescription=Pwn test fixture\n[Service]\nExecStart=/usr/bin/sleep infinity\n')
    assert command('sudo', 'test', '!', '-e', unit, check=False).returncode == 0
    try:
        command('sudo', 'install', '-m', '644', str(fixture), unit)
        command('sudo', 'systemctl', 'daemon-reload')
        invoke('start', 'no')
        assert command('systemctl', 'is-active', '--quiet', 'pwn-fixture.service', check=False).returncode != 0
        invoke('start', 'start')
        command('systemctl', 'is-active', '--quiet', 'pwn-fixture.service')
        invoke('stop')
        assert command('systemctl', 'is-active', '--quiet', 'pwn-fixture.service', check=False).returncode != 0
        print('SYSTEM_SERVICE_CONFIRM_START_STOP_OK', flush=True)
    finally:
        command('sudo', 'systemctl', 'stop', 'pwn-fixture.service', check=False)
        command('sudo', 'rm', '-f', unit, check=False)
        command('sudo', 'systemctl', 'daemon-reload', check=False)
