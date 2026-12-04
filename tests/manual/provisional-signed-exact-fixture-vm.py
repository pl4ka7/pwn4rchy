#!/usr/bin/env python3
import hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
archive = Path(sys.argv[1])
expected = 'b2536b39f9810636d3d2e7751858ffff76bda94a7fe23d7285debad8b32bdddf'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == expected
with tempfile.TemporaryDirectory(prefix='pwn-signed-exact-') as name:
    root = Path(name)
    gh = root / 'gnupg'
    gh.mkdir(mode=0o700)
    gpg = ['gpg', '--homedir', str(gh), '--batch', '--pinentry-mode', 'loopback', '--passphrase', '']
    try:
        subprocess.run([*gpg, '--quick-generate-key', 'VM Fixture <fixture@example.invalid>', 'ed25519', 'sign', '0'], capture_output=True, check=True, timeout=60)
        listing = subprocess.run([*gpg, '--with-colons', '--list-keys'], capture_output=True, text=True, check=True).stdout
        fingerprint = next(line.split(':')[9] for line in listing.splitlines() if line.startswith('fpr:'))
        keyring = root / 'keyring.gpg'
        keyring.write_bytes(subprocess.run([*gpg, '--export', fingerprint], capture_output=True, check=True).stdout)
        signature = root / 'candidate.sig'
        subprocess.run([*gpg, '--detach-sign', '--output', str(signature), str(archive)], capture_output=True, check=True, timeout=60)
        env = {**os.environ, 'XDG_STATE_HOME': str(root / 'state'), 'OMARCHY_PATH': '/usr/share/omarchy', 'LC_ALL': 'C'}
        state = root / 'state/pwn4rchy/signed-release-state.json'
        pwn = str(Path.home() / '.local/bin/pwn')
        cmd = [pwn, 'upgrade', '--archive', str(archive), '--signature', str(signature), '--keyring', str(keyring), '--fingerprint', fingerprint]
        for flags in (['--dry-run'], []):
            result = subprocess.run([*cmd, *flags], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=180)
            print('SIGNED_EXACT', ' '.join(flags) or 'apply', 'exit', result.returncode, flush=True)
            print(result.stdout, result.stderr, flush=True)
            assert result.returncode == 0
            if flags:
                assert not state.exists()
        value = json.loads(state.read_text())
        assert value['sequence'] == 1 and value['sha256'] == expected, value
        print('SIGNED_EXACT_ARCHIVE_APPLIED_AND_SEQUENCE_RECORDED_OK', flush=True)
    finally:
        subprocess.run(['gpgconf', '--homedir', str(gh), '--kill', 'gpg-agent'], capture_output=True, check=False)
