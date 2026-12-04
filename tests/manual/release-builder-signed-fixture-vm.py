#!/usr/bin/env python3
"""Exercise the release builder and signed dry-run in a disposable VM."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

project = Path.cwd()
pwn = Path.home() / '.local/bin/pwn'
release = project / 'RELEASE.json'
assert not release.exists() and not release.is_symlink()
with tempfile.TemporaryDirectory(prefix='pwn-builder-signed-') as name:
    root = Path(name)
    home = root / 'gnupg'
    home.mkdir(mode=0o700)
    gpg = ['gpg', '--homedir', str(home), '--batch', '--pinentry-mode', 'loopback', '--passphrase', '']
    try:
        subprocess.run([*gpg, '--quick-generate-key', 'VM Fixture <fixture@example.invalid>',
                        'ed25519', 'sign', '0'], check=True, capture_output=True, timeout=60)
        listing = subprocess.run([*gpg, '--with-colons', '--list-keys'], check=True, capture_output=True, text=True).stdout
        fingerprint = next(line.split(':')[9] for line in listing.splitlines() if line.startswith('fpr:'))
        keyring = root / 'keyring.gpg'
        keyring.write_bytes(subprocess.run([*gpg, '--export', fingerprint], check=True, capture_output=True).stdout)
        release.write_text(json.dumps({'format': 1, 'sequence': 1, 'version': 'fixture-only'}))
        archive, signature = root / 'candidate.tar.gz', root / 'candidate.sig'
        subprocess.run(['python3', 'scripts/package.py', '--release', '--output', str(archive)], check=True, timeout=60)
        subprocess.run(['sha256sum', '-c', archive.name + '.sha256'], cwd=root, check=True)
        subprocess.run([*gpg, '--detach-sign', '--output', str(signature), str(archive)], check=True, capture_output=True)
        env = {**os.environ, 'XDG_STATE_HOME': str(root / 'state')}
        result = subprocess.run([str(pwn), 'upgrade', '--archive', str(archive), '--signature', str(signature),
                                 '--keyring', str(keyring), '--fingerprint', fingerprint, '--dry-run'],
                                env=env, capture_output=True, text=True, timeout=120)
        assert result.returncode == 0 and 'Signed release fixture-only' in result.stdout, (result.stdout, result.stderr)
        assert not (root / 'state/pwn4rchy/signed-release-state.json').exists()
        print('RELEASE_BUILDER_CHECKSUM_SIGNED_UPGRADE_DRY_RUN_OK', flush=True)
    finally:
        release.unlink(missing_ok=True)
        subprocess.run(['gpgconf', '--homedir', str(home), '--kill', 'gpg-agent'], capture_output=True, check=False)
