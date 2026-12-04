#!/usr/bin/env python3
"""Exercise signed release sequencing in a disposable VM using an ephemeral key."""
from io import BytesIO
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

pwn = Path.home() / '.local/bin/pwn'
source_archive = Path(sys.argv[1])
with tempfile.TemporaryDirectory(prefix='pwn-release-sequence-') as name:
    root = Path(name)
    gpg_home = root / 'gnupg'
    gpg_home.mkdir(mode=0o700)
    gpg = ['gpg', '--homedir', str(gpg_home), '--batch', '--pinentry-mode', 'loopback', '--passphrase', '']
    subprocess.run([*gpg, '--quick-generate-key', 'VM Fixture <fixture@example.invalid>', 'ed25519', 'sign', '0'], capture_output=True, check=True, timeout=60)
    listing = subprocess.run([*gpg, '--with-colons', '--list-keys'], capture_output=True, text=True, check=True, timeout=30).stdout
    fingerprint = next(line.split(':')[9] for line in listing.splitlines() if line.startswith('fpr:'))
    keyring = root / 'keyring.gpg'
    keyring.write_bytes(subprocess.run([*gpg, '--export', fingerprint], capture_output=True, check=True, timeout=30).stdout)
    def make_release(sequence):
        target = root / f'release-{sequence}.tar.gz'
        with tarfile.open(source_archive, 'r:gz') as old, tarfile.open(target, 'w:gz') as new:
            for member in old:
                assert member.name != 'pwn4rchy/RELEASE.json'
                data = old.extractfile(member) if member.isfile() else None
                new.addfile(member, data)
            data = json.dumps({'format': 1, 'sequence': sequence, 'version': f'v{sequence}-fixture'}).encode()
            member = tarfile.TarInfo('pwn4rchy/RELEASE.json')
            member.size = len(data)
            member.mode = 0o644
            new.addfile(member, BytesIO(data))
        signature = root / f'release-{sequence}.sig'
        subprocess.run([*gpg, '--detach-sign', '--output', str(signature), str(target)], capture_output=True, check=True, timeout=60)
        return target, signature
    older, newer = make_release(1), make_release(2)
    env = {**os.environ, 'XDG_STATE_HOME': str(root / 'state')}
    state = root / 'state/pwn4rchy/signed-release-state.json'
    def call(pair, *flags):
        archive, signature = pair
        return subprocess.run([str(pwn), 'upgrade', '--archive', str(archive), '--signature', str(signature),
                               '--keyring', str(keyring), '--fingerprint', fingerprint, *flags],
                              capture_output=True, text=True, env=env, timeout=120)
    result = call(newer, '--dry-run')
    assert result.returncode == 0 and not state.exists(), (result.stdout, result.stderr)
    result = call(newer)
    assert result.returncode == 0, (result.stdout, result.stderr)
    value = json.loads(state.read_text())
    assert value['sequence'] == 2 and value['sha256'] == hashlib.sha256(newer[0].read_bytes()).hexdigest()
    before = state.read_bytes()
    result = call(older, '--dry-run')
    assert result.returncode != 0 and 'older than or conflicts' in result.stderr, (result.stdout, result.stderr)
    result = call(older, '--allow-downgrade')
    assert result.returncode == 0 and state.read_bytes() == before, (result.stdout, result.stderr)
    print('SIGNED_SEQUENCE_DRY_RUN_APPLY_REPLAY_REJECT_RECOVERY_OK')
    # GnuPG creates an emergency revocation certificate for the ephemeral key.
    certificate = (gpg_home / 'openpgp-revocs.d' / (fingerprint + '.rev')).read_text()
    certificate = certificate.replace(':-----BEGIN PGP PUBLIC KEY BLOCK-----', '-----BEGIN PGP PUBLIC KEY BLOCK-----')
    subprocess.run([*gpg, '--import'], input=certificate.encode(), capture_output=True, check=True, timeout=30)
    keyring.write_bytes(subprocess.run([*gpg, '--export', fingerprint], capture_output=True, check=True, timeout=30).stdout)
    result = call(newer, '--dry-run')
    assert result.returncode != 0 and 'revoked' in result.stderr, (result.stdout, result.stderr)
    assert 'Verified signature for fingerprint' not in result.stdout and state.read_bytes() == before
    print('SIGNED_UPDATE_REJECTS_REVOKED_KEY_BEFORE_INSTALLER_OK')
    subprocess.run(['gpgconf', '--homedir', str(gpg_home), '--kill', 'gpg-agent'], capture_output=True, check=False)
