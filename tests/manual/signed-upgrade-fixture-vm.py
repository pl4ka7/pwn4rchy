#!/usr/bin/env python3
"""Verify local signed updates using an ephemeral test key in the VM."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

archive_input = Path(sys.argv[1])
pwn = str(Path.home() / '.local/bin/pwn')
env = {**os.environ, 'LC_ALL': 'C', 'OMARCHY_PATH': '/usr/share/omarchy'}
menu = Path.home() / '.config/omarchy/extensions/omarchy-menu.jsonc'


def call(command, expected=0, **kwargs):
    result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=120, **kwargs)
    print('COMMAND', ' '.join(map(str, command[:3])), 'EXIT', result.returncode, flush=True)
    if result.returncode != expected:
        print(result.stdout, result.stderr, flush=True)
    assert result.returncode == expected
    return result


with tempfile.TemporaryDirectory(prefix='pwn-vm-test-signing-') as name:
    root = Path(name)
    gpg_home = root / 'gnupg'
    gpg_home.mkdir(mode=0o700)
    gpg = ['gpg', '--homedir', str(gpg_home), '--batch', '--pinentry-mode', 'loopback', '--passphrase', '']
    call([*gpg, '--quick-generate-key', 'VM Fixture <fixture@example.invalid>', 'ed25519', 'sign', '0'])
    listing = call([*gpg, '--with-colons', '--list-keys']).stdout
    fingerprint = next(line.split(':')[9] for line in listing.splitlines() if line.startswith('fpr:'))
    keyring = root / 'trusted.gpg'
    exported = subprocess.run([*gpg, '--export', fingerprint], env=env, capture_output=True, check=True, timeout=30)
    keyring.write_bytes(exported.stdout)
    archive = root / 'candidate.tar.gz'
    shutil.copyfile(archive_input, archive)
    signature = root / 'candidate.sig'
    call([*gpg, '--detach-sign', '--output', str(signature), str(archive)])
    call([pwn, 'install', 'profile-network'])
    selections = json.loads(call([pwn, 'selections', '--json']).stdout)
    digest = lambda: hashlib.sha256(menu.read_bytes()).hexdigest()
    before = digest()
    base = [pwn, 'upgrade', '--archive', str(archive), '--signature', str(signature),
            '--keyring', str(keyring), '--fingerprint', fingerprint]
    dry = call([*base, '--dry-run'])
    assert 'Verified signature' in dry.stdout and digest() == before
    call(base)
    assert json.loads(call([pwn, 'selections', '--json']).stdout) == selections
    before_tamper = digest()
    with archive.open('ab') as stream:
        stream.write(b'tampered')
    rejected = call([*base, '--dry-run'], expected=1)
    assert 'Signature verification failed' in rejected.stderr and digest() == before_tamper
    print('SIGNED_UPGRADE_AND_TAMPER_REJECTION_OK', flush=True)
