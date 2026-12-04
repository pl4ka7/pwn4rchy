#!/usr/bin/env python3
"""Run a VM-only command in a PTY and accept the observed pacman prompt."""
import errno
import os
import pty
import re
import select
import signal
import sys
import time

if len(sys.argv) < 2:
    sys.exit("usage: confirm-package-pty.py command [args...]")
pid, fd = pty.fork()
if pid == 0:
    os.execvp(sys.argv[1], sys.argv[1:])

seen = b""
prompt = re.compile(rb"Proceed with installation\?|Enter a number \(default=[0-9]+\):")
deadline = time.monotonic() + 600
try:
    while True:
        if time.monotonic() > deadline:
            os.kill(pid, signal.SIGTERM)
            raise TimeoutError("VM installation timed out")
        ready, _, _ = select.select([fd], [], [], 1)
        if not ready:
            continue
        try:
            chunk = os.read(fd, 65536)
        except OSError as exc:
            if exc.errno == errno.EIO:
                break
            raise
        if not chunk:
            break
        os.write(sys.stdout.fileno(), chunk)
        seen = (seen + chunk)[-8192:]
        match = prompt.search(seen)
        if match:
            os.write(fd, b"\n")
            seen = seen[match.end():]
finally:
    os.close(fd)
_, status = os.waitpid(pid, 0)
sys.exit(os.waitstatus_to_exitcode(status))
