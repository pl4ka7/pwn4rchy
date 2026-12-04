import argparse
import hashlib
import json
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import common
import pwn
import signed_archive
import release_policy


def archive_with(path, entries):
    with tarfile.open(path, 'w:gz') as archive:
        for name, content, kind in entries:
            info = tarfile.TarInfo(name)
            info.mode = 0o755 if name.endswith('install.sh') else 0o644
            if kind == 'link':
                info.type = tarfile.SYMTYPE
                info.linkname = '../../outside'
                archive.addfile(info)
            else:
                info.size = len(content)
                archive.addfile(info, BytesIO(content))


class SignedArchiveTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(release_policy, 'STATE', self.root / ('policy-' + self._testMethodName))
        patcher.start()
        self.addCleanup(patcher.stop)

    @classmethod
    def setUpClass(cls):
        if not shutil.which('gpg') or not shutil.which('gpgv'):
            raise unittest.SkipTest('gpg and gpgv are required')
        cls.temp = tempfile.TemporaryDirectory(prefix='pwn-test-signing-')
        cls.root = Path(cls.temp.name)
        cls.gpg_home = cls.root / 'gnupg'
        cls.gpg_home.mkdir(mode=0o700)
        cls.gpg = ['gpg', '--homedir', str(cls.gpg_home), '--batch', '--pinentry-mode', 'loopback', '--passphrase', '']
        subprocess.run([*cls.gpg, '--quick-generate-key', 'Pwn4rchy Test Fixture <fixture@example.invalid>',
                        'ed25519', 'sign', '0'], check=True, capture_output=True, timeout=30)
        listing = subprocess.run([*cls.gpg, '--with-colons', '--list-keys'], check=True, capture_output=True, text=True)
        cls.fingerprint = next(line.split(':')[9] for line in listing.stdout.splitlines() if line.startswith('fpr:'))
        cls.keyring = cls.root / 'trusted.gpg'
        with cls.keyring.open('wb') as stream:
            subprocess.run([*cls.gpg, '--export', cls.fingerprint], check=True, stdout=stream)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def signed(self, entries):
        archive = self.root / 'fixture.tar.gz'
        signature = self.root / 'fixture.sig'
        archive_with(archive, entries)
        signature.unlink(missing_ok=True)
        subprocess.run([*self.gpg, '--detach-sign', '--output', str(signature), str(archive)],
                       check=True, capture_output=True, timeout=30)
        return archive, signature

    def test_snapshot_copy_enforces_limit_while_reading(self):
        source, target = self.root / 'large-input', self.root / 'limited-output'
        source.write_bytes(b'12345')
        target.unlink(missing_ok=True)
        with self.assertRaisesRegex(common.PwnError, 'size limit'):
            signed_archive.copy_limited(source, target, 4)

    def test_signed_archive_is_verified_before_private_extraction(self):
        archive, signature = self.signed([('pwn4rchy/install.sh', b'#!/bin/sh\n', 'file')])
        expected_hash = hashlib.sha256(archive.read_bytes()).hexdigest()
        with redirect_stdout(StringIO()) as output:
            with signed_archive.verified_tree(archive, signature, self.keyring, self.fingerprint) as source:
                self.assertTrue((source / 'install.sh').is_file())
                self.assertTrue(os.access(source / 'install.sh', os.X_OK))
                temporary = source.parent.parent
        self.assertIn('Verified archive SHA-256: ' + expected_hash, output.getvalue())
        self.assertFalse(temporary.exists())
        with self.assertRaisesRegex(common.PwnError, 'fingerprint did not match'):
            with signed_archive.verified_tree(archive, signature, self.keyring, 'A' * 40):
                self.fail('unexpected valid signer')
        archive.write_bytes(archive.read_bytes() + b'tampered')
        with self.assertRaisesRegex(common.PwnError, 'Signature verification failed'):
            with signed_archive.verified_tree(archive, signature, self.keyring, self.fingerprint):
                self.fail('unexpected valid signature')

    def test_signed_unsafe_archives_are_rejected(self):
        for name, kind in [('pwn4rchy/../../outside', 'file'), ('pwn4rchy/link', 'link')]:
            with self.subTest(name=name):
                archive, signature = self.signed([(name, b'data', kind)])
                with self.assertRaises(common.PwnError):
                    with signed_archive.verified_tree(archive, signature, self.keyring, self.fingerprint):
                        self.fail('unsafe archive extracted')

    def test_revoked_key_in_supplied_keyring_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix='pwn-revocation-fixture-') as name:
            home = Path(name)
            gpg = ['gpg', '--homedir', str(home), '--batch', '--pinentry-mode', 'loopback', '--passphrase', '']
            subprocess.run([*gpg, '--quick-generate-key', 'Revoked Fixture <revoked@example.invalid>',
                            'ed25519', 'sign', '0'], check=True, capture_output=True, timeout=30)
            listing = subprocess.run([*gpg, '--with-colons', '--list-keys'], check=True, capture_output=True, text=True)
            fingerprint = next(line.split(':')[9] for line in listing.stdout.splitlines() if line.startswith('fpr:'))
            archive, signature, keyring = home / 'fixture.tar.gz', home / 'fixture.sig', home / 'revoked.gpg'
            archive_with(archive, [('pwn4rchy/install.sh', b'#!/bin/sh\n', 'file')])
            subprocess.run([*gpg, '--detach-sign', '--output', str(signature), str(archive)], check=True, capture_output=True)
            certificate = (home / 'openpgp-revocs.d' / (fingerprint + '.rev')).read_text()
            certificate = certificate.replace(':-----BEGIN PGP PUBLIC KEY BLOCK-----', '-----BEGIN PGP PUBLIC KEY BLOCK-----')
            subprocess.run([*gpg, '--import'], input=certificate.encode(), check=True, capture_output=True)
            keyring.write_bytes(subprocess.run([*gpg, '--export', fingerprint], check=True, capture_output=True).stdout)
            with self.assertRaisesRegex(common.PwnError, 'revoked'):
                with signed_archive.verified_tree(archive, signature, keyring, fingerprint):
                    self.fail('revoked key accepted')

    def test_expired_key_in_supplied_keyring_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix='pwn-expired-key-fixture-') as name:
            home = Path(name)
            gpg = ['gpg', '--homedir', str(home), '--batch', '--pinentry-mode', 'loopback', '--passphrase', '']
            previous = [*gpg, '--faked-system-time', str(int(time.time()) - 3 * 86400)]
            subprocess.run([*previous, '--quick-generate-key', 'Expired Fixture <expired@example.invalid>',
                            'ed25519', 'sign', '1d'], check=True, capture_output=True, timeout=30)
            listing = subprocess.run([*gpg, '--with-colons', '--list-keys'], check=True, capture_output=True, text=True)
            fingerprint = next(line.split(':')[9] for line in listing.stdout.splitlines() if line.startswith('fpr:'))
            archive, signature, keyring = home / 'fixture.tar.gz', home / 'fixture.sig', home / 'expired.gpg'
            archive_with(archive, [('pwn4rchy/install.sh', b'#!/bin/sh\n', 'file')])
            subprocess.run([*previous, '--detach-sign', '--output', str(signature), str(archive)], check=True, capture_output=True)
            keyring.write_bytes(subprocess.run([*gpg, '--export', fingerprint], check=True, capture_output=True).stdout)
            with self.assertRaisesRegex(common.PwnError, 'expired'):
                with signed_archive.verified_tree(archive, signature, keyring, fingerprint):
                    self.fail('expired key accepted')

    def test_upgrade_invokes_source_only_after_successful_verification(self):
        archive, signature = self.signed([('pwn4rchy/install.sh', b'#!/bin/sh\n', 'file')])
        args = argparse.Namespace(source=None, archive=str(archive), signature=str(signature),
                                  keyring=str(self.keyring), fingerprint=self.fingerprint, dry_run=True)
        with patch.object(pwn, 'upgrade_source', return_value=0) as install, redirect_stdout(StringIO()):
            self.assertEqual(pwn.upgrade(args), 0)
            install.assert_called_once()
            self.assertTrue(install.call_args.args[1])
        args.fingerprint = 'B' * 40
        with patch.object(pwn, 'upgrade_source') as install, self.assertRaises(common.PwnError):
            pwn.upgrade(args)
        install.assert_not_called()

    def test_signed_upgrade_skips_recorded_selection_before_install(self):
        catalog = b'{"categories":{},"profiles":{},"tools":{"artex":{},"nmap":{}}}'
        archive, signature = self.signed([('pwn4rchy/install.sh', b'#!/bin/sh\n', 'file'),
                                          ('pwn4rchy/omarchy/catalog.json', catalog, 'file')])
        args = argparse.Namespace(source=None, archive=str(archive), signature=str(signature),
                                  keyring=str(self.keyring), fingerprint=self.fingerprint, dry_run=True,
                                  skip_selection=['artex'])
        with patch.object(pwn, 'read_selection', return_value=['artex', 'nmap']), \
             patch.object(pwn, 'run', return_value=0) as run, redirect_stdout(StringIO()):
            self.assertEqual(pwn.upgrade(args), 0)
        self.assertEqual(run.call_args.args[0][1:], ['--no-keybinding', '--no-bar', '--custom', 'nmap', '--dry-run'])

    def test_signed_release_sequence_rejects_replay_and_allows_explicit_recovery(self):
        def candidate(name, sequence, payload=b'#!/bin/sh\n'):
            entries = [('pwn4rchy/install.sh', payload, 'file')]
            if sequence is not None:
                manifest = json.dumps({'format': 1, 'sequence': sequence, 'version': f'v{sequence}'}).encode()
                entries.append(('pwn4rchy/RELEASE.json', manifest, 'file'))
            archive, signature = self.signed(entries)
            result = self.root / (name + '.tar.gz'), self.root / (name + '.sig')
            shutil.copyfile(archive, result[0])
            shutil.copyfile(signature, result[1])
            return result

        newer = candidate('release-2', 2)
        older = candidate('release-1', 1)
        reused = candidate('release-2-altered', 2, b'#!/bin/sh\n# different\n')
        unversioned = candidate('legacy', None)
        args = argparse.Namespace(source=None, archive=str(newer[0]), signature=str(newer[1]),
                                  keyring=str(self.keyring), fingerprint=self.fingerprint, dry_run=True)
        with patch.object(pwn, 'upgrade_source', return_value=0), redirect_stdout(StringIO()):
            self.assertEqual(pwn.upgrade(args), 0)
        self.assertFalse(release_policy.STATE.exists(), 'dry-run must not write policy state')
        args.dry_run = False
        # A failed installer still reserves the attempted signed sequence.
        with patch.object(pwn, 'upgrade_source', return_value=7), redirect_stdout(StringIO()):
            self.assertEqual(pwn.upgrade(args), 7)
        before = (release_policy.STATE / 'signed-release-state.json').read_bytes()
        self.assertEqual(release_policy.current()['sequence'], 2)
        for archive, signature in (older, reused, unversioned):
            args.archive, args.signature = str(archive), str(signature)
            with patch.object(pwn, 'upgrade_source') as run, redirect_stdout(StringIO()), self.assertRaises(common.PwnError):
                pwn.upgrade(args)
            run.assert_not_called()
            args.allow_downgrade = True
            with patch.object(pwn, 'upgrade_source', return_value=0), redirect_stdout(StringIO()):
                self.assertEqual(pwn.upgrade(args), 0)
            self.assertEqual((release_policy.STATE / 'signed-release-state.json').read_bytes(), before)
            args.allow_downgrade = False
        args.archive, args.signature = map(str, newer)
        with patch.object(pwn, 'upgrade_source', return_value=0), redirect_stdout(StringIO()):
            self.assertEqual(pwn.upgrade(args), 0)
        self.assertEqual((release_policy.STATE / 'signed-release-state.json').read_bytes(), before)

    def test_invalid_or_linked_release_state_is_preserved(self):
        release_policy.STATE.mkdir(parents=True)
        state = release_policy.STATE / 'signed-release-state.json'
        state.write_text('null')
        with self.assertRaises(common.PwnError):
            release_policy.current()
        self.assertEqual(state.read_text(), 'null')
        state.unlink()
        target = self.root / 'personal-state'
        target.write_text('personal')
        state.symlink_to(target)
        with self.assertRaises(common.PwnError):
            release_policy.current()
        self.assertEqual(target.read_text(), 'personal')

    def test_concurrent_signed_update_is_rejected(self):
        with release_policy.upgrade_lock():
            with self.assertRaisesRegex(common.PwnError, 'Another signed update'):
                with release_policy.upgrade_lock():
                    self.fail('unexpected second lock')


if __name__ == '__main__':
    unittest.main()
