#!/usr/bin/env python3
"""Exercise a removed profile on a disposable Omarchy VM only."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

home = Path.home()
record = home / '.local/state/pwn4rchy/selected-items.json'
record.parent.mkdir(parents=True, exist_ok=True)
record.write_text(json.dumps({'version': 1, 'items': ['nmap', 'artex', 'profile-removed-fixture']}))
record.chmod(0o600)
before = hashlib.sha256(record.read_bytes()).hexdigest()
command = [str(home / '.local/bin/pwn'), 'upgrade', '--source', str(Path.cwd()), '--dry-run']
blocked = subprocess.run(command, capture_output=True, text=True, timeout=90)
assert blocked.returncode != 0 and 'profile-removed-fixture' in blocked.stderr, blocked.stderr
result = subprocess.run(command + ['--skip-unavailable', '--skip-selection', 'artex'], capture_output=True, text=True, timeout=90)
assert result.returncode == 0, (result.stdout, result.stderr)
assert 'profile-removed-fixture' in result.stdout and 'explicitly skipped' in result.stdout and '--custom nmap' in result.stdout, result.stdout
assert hashlib.sha256(record.read_bytes()).hexdigest() == before
print('UPGRADE_SKIPS_REMOVED_AND_PRESERVES_SELECTION_OK')

# Sign the local candidate with a disposable VM key and apply the update.
with tempfile.TemporaryDirectory(prefix='pwn-skip-sign-') as name:
    root = Path(name)
    gnupg = root / 'gnupg'
    gnupg.mkdir(mode=0o700)
    gpg = ['gpg', '--homedir', str(gnupg), '--batch', '--pinentry-mode', 'loopback', '--passphrase', '']
    subprocess.run([*gpg, '--quick-generate-key', 'VM Fixture <fixture@example.invalid>', 'ed25519', 'sign', '0'],
                   capture_output=True, check=True, timeout=60)
    listing = subprocess.run([*gpg, '--with-colons', '--list-keys'], capture_output=True, text=True, check=True, timeout=30)
    fingerprint = next(line.split(':')[9] for line in listing.stdout.splitlines() if line.startswith('fpr:'))
    keyring = root / 'keyring.gpg'
    keyring.write_bytes(subprocess.run([*gpg, '--export', fingerprint], capture_output=True, check=True, timeout=30).stdout)
    archive = Path(sys.argv[1])
    signature = root / 'candidate.sig'
    subprocess.run([*gpg, '--detach-sign', '--output', str(signature), str(archive)], capture_output=True, check=True, timeout=60)
    signed = [str(home / '.local/bin/pwn'), 'upgrade', '--archive', str(archive), '--signature', str(signature),
              '--keyring', str(keyring), '--fingerprint', fingerprint, '--skip-unavailable', '--skip-selection', 'artex']
    result = subprocess.run(signed, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert 'Verified signature' in result.stdout and 'profile-removed-fixture' in result.stdout and 'explicitly skipped' in result.stdout, result.stdout
    assert hashlib.sha256(record.read_bytes()).hexdigest() == before
    print('SIGNED_UPGRADE_APPLIED_SKIPPED_AND_HISTORY_PRESERVED_OK')
