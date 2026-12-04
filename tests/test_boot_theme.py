"""Guard ownership when staging the Plymouth theme."""
from contextlib import contextmanager, redirect_stderr
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import struct
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('boot_theme', ROOT / 'boot/install-theme.py')
boot_theme = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boot_theme)


@contextmanager
def migration_fixture(rebuild_failure=False):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        esp, backups, themes = root / 'esp', root / 'backups', root / 'themes'
        source, destination = root / 'source', themes / 'pwn4rchy'
        for path in (esp, backups, themes, source, destination):
            path.mkdir()
        config, manifest, image = root / 'config', root / 'legacy.json', esp / 'kernel.efi'
        config.write_bytes(b'old-config')
        image.write_bytes(b'old-efi')
        (source / 'logo.png').write_bytes(b'new-logo')
        (destination / 'logo.png').write_bytes(b'old-logo')
        manifest.write_text(json.dumps({'logo.png': hashlib.sha256(b'old-logo').hexdigest()}))
        manifest_hash = hashlib.sha256(manifest.read_bytes()).hexdigest()
        def fake_cmd(*args, capture=False):
            if args[:1] == ('plymouth-set-default-theme',):
                return 'pwn4rchy\n' if len(args) == 1 else None
            if args[:1] == ('limine-mkinitcpio',):
                image.write_bytes(b'partial-efi' if rebuild_failure else
                                  (b'old-efi' if (destination / 'logo.png').read_bytes() == b'old-logo' else b'new-efi'))
                if rebuild_failure:
                    raise subprocess.CalledProcessError(1, args)
                return None
            if args[:1] in (('tar',), ('sync',)):
                return subprocess.run(args, check=True, text=True, capture_output=capture).stdout
            raise AssertionError(f'Unexpected command: {args}')
        with patch.object(boot_theme, 'ESP', esp), patch.object(boot_theme, 'BACKUPS', backups), \
             patch.object(boot_theme, 'CONFIG', config), patch.object(boot_theme, 'SOURCE', source), \
             patch.object(boot_theme, 'DEST', destination), patch.object(boot_theme, 'ASSETS', {'logo.png'}), \
             patch.object(boot_theme, 'LEGACY_MANIFEST', manifest), \
             patch.object(boot_theme, 'LEGACY_MANIFEST_SHA256', manifest_hash), \
             patch.object(boot_theme, 'LEGACY_MANIFEST_V2', manifest), \
             patch.object(boot_theme, 'LEGACY_MANIFEST_V2_SHA256', manifest_hash), \
             patch.object(boot_theme, 'LEGACY_MANIFEST_V3', manifest), \
             patch.object(boot_theme, 'LEGACY_MANIFEST_V3_SHA256', manifest_hash), \
             patch.object(boot_theme, 'cmd', side_effect=fake_cmd), \
             patch.object(boot_theme, 'validate_image'), patch.object(boot_theme, 'preflight', return_value='part'):
            yield root, esp, backups, config, source, destination, image


@contextmanager
def fresh_fixture():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        esp, backups, config = root / 'esp', root / 'backups', root / 'plymouthd.conf'
        esp.mkdir()
        backups.mkdir()
        image = esp / 'kernel.efi'
        image.write_bytes(b'old-efi')
        config.write_text('omarchy\n')

        def fake_cmd(*args, capture=False):
            if args[0] == 'plymouth-set-default-theme':
                if len(args) == 1:
                    return config.read_text().splitlines()[0] + '\n'
                config.write_text(args[1] + '\n')
                return None
            if args[0] == 'limine-mkinitcpio':
                image.write_bytes(b'generated-' + config.read_text().splitlines()[0].encode())
                return None
            if args[0] in ('tar', 'sync'):
                return subprocess.run(args, check=True, text=True, capture_output=capture).stdout
            raise AssertionError(f'Unexpected command: {args}')

        with patch.object(boot_theme, 'ESP', esp), patch.object(boot_theme, 'BACKUPS', backups), \
             patch.object(boot_theme, 'CONFIG', config), patch.object(boot_theme, 'cmd', side_effect=fake_cmd), \
             patch.object(boot_theme, 'theme_state', return_value='missing'), \
             patch.object(boot_theme, 'staged_theme'), patch.object(boot_theme, 'validate_image'):
            yield root, esp, backups, config, image


class BootThemeTests(unittest.TestCase):
    def test_fresh_install_rollback_rejects_later_efi_and_config_edits(self):
        for changed in ('efi', 'config'):
            with self.subTest(changed=changed), fresh_fixture() as (_, esp, backups, config, image):
                boot_theme.apply('part')
                if changed == 'efi':
                    (esp / 'personal.efi').write_bytes(b'personal')
                else:
                    config.write_text('pwn4rchy\n# personal change\n')
                expected_config, expected_image = config.read_bytes(), image.read_bytes()
                with self.assertRaisesRegex(boot_theme.BootError, 'changed after installation'):
                    boot_theme.rollback('part')
                self.assertEqual(config.read_bytes(), expected_config)
                self.assertEqual(image.read_bytes(), expected_image)
                self.assertEqual(json.loads(next(backups.glob('*/status.json')).read_text())['status'], 'applied')

    @unittest.skipUnless(hasattr(os, 'fork'), 'requires POSIX process isolation')
    def test_fresh_install_interruption_after_selection_requires_review(self):
        with fresh_fixture() as (_, _, backups, config, image):
            pid = os.fork()
            if pid == 0:
                boot_theme.validate_image.side_effect = lambda *args: os._exit(98)
                boot_theme.apply('part')
                os._exit(1)
            _, status = os.waitpid(pid, 0)
            self.assertEqual(os.WEXITSTATUS(status), 98)
            self.assertEqual(json.loads(next(backups.glob('*/status.json')).read_text())['status'], 'pending')
            before_config, before_image = config.read_bytes(), image.read_bytes()
            with self.assertRaisesRegex(boot_theme.BootError, 'configuration changed after installation'):
                boot_theme.rollback('part')
            self.assertEqual(config.read_bytes(), before_config)
            self.assertEqual(image.read_bytes(), before_image)

    def test_fresh_install_allows_seed_rotation_and_restores_config(self):
        with fresh_fixture() as (_, esp, backups, config, _):
            (esp / 'loader').mkdir()
            seed = esp / 'loader/random-seed'
            seed.write_bytes(b'initial')
            boot_theme.apply('part')
            seed.write_bytes(b'rotated')
            boot_theme.rollback('part')
            self.assertEqual(config.read_text(), 'omarchy\n')
            self.assertEqual(seed.read_bytes(), b'rotated')
            self.assertEqual(json.loads(next(backups.glob('*/status.json')).read_text())['status'], 'restored')

    def test_older_fresh_transaction_without_fingerprints_is_not_overwritten(self):
        with fresh_fixture() as (_, _, backups, config, _):
            boot_theme.apply('part')
            journal = next(backups.glob('*/status.json'))
            data = json.loads(journal.read_text())
            data.pop('fresh')
            journal.write_text(json.dumps(data))
            with self.assertRaisesRegex(boot_theme.BootError, 'lacks safe rollback fingerprints'):
                boot_theme.rollback('part')
            self.assertEqual(config.read_text(), 'pwn4rchy\n')

    def test_reveal_frames_match_the_native_width_and_common_canvas(self):
        theme = ROOT / 'boot/pwn4rchy'
        dimensions = []
        for name in ['logo.png', *(f'reveal-{index}.png' for index in range(1, 20))]:
            header = (theme / name).read_bytes()[:24]
            self.assertEqual(header[:8], b'\x89PNG\r\n\x1a\n')
            dimensions.append(struct.unpack('>II', header[16:24]))
        self.assertEqual(set(dimensions), {(800, 160)})

    def test_unsupported_platform_creates_no_boot_transaction_state(self):
        for machine, efi_present in (('aarch64', True), ('x86_64', False)):
            for action in ('apply', 'rollback'):
                with self.subTest(machine=machine, efi_present=efi_present, action=action), \
                     tempfile.TemporaryDirectory() as directory:
                    backups = Path(directory) / 'boot-state'
                    with patch.object(boot_theme, 'BACKUPS', backups), \
                         patch.object(boot_theme.os, 'geteuid', return_value=0), \
                         patch.object(boot_theme.os, 'uname', return_value=SimpleNamespace(machine=machine)), \
                         patch.object(boot_theme.Path, 'is_dir', return_value=efi_present), \
                         patch('sys.argv', ['install-theme.py', action]), \
                         redirect_stderr(io.StringIO()) as stderr:
                        self.assertEqual(boot_theme.main(), 1)
                    self.assertIn('supports x86_64 UEFI', stderr.getvalue())
                    self.assertFalse(backups.exists())

    def test_recognizes_exact_previous_theme_but_never_overwrites_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, destination, manifest = root / 'source', root / 'destination', root / 'legacy.json'
            source.mkdir()
            destination.mkdir()
            (source / 'logo.png').write_bytes(b'current')
            (destination / 'logo.png').write_bytes(b'legacy')
            manifest.write_text(json.dumps({'logo.png': hashlib.sha256(b'legacy').hexdigest()}))
            manifest_hash = hashlib.sha256(manifest.read_bytes()).hexdigest()
            with patch.object(boot_theme, 'SOURCE', source), patch.object(boot_theme, 'DEST', destination), \
                 patch.object(boot_theme, 'ASSETS', {'logo.png'}), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST', manifest), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST_SHA256', manifest_hash), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST_V2', manifest), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST_V2_SHA256', manifest_hash), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST_V3', manifest), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST_V3_SHA256', manifest_hash):
                self.assertEqual(boot_theme.theme_state(), 'previous-known')
                with self.assertRaisesRegex(boot_theme.BootError, 'requires the migration workflow'):
                    boot_theme.staged_theme()
                self.assertEqual((destination / 'logo.png').read_bytes(), b'legacy')
                (destination / 'logo.png').write_bytes(b'customized')
                self.assertEqual(boot_theme.theme_state(), 'unrecognized')
                with self.assertRaises(boot_theme.BootError):
                    boot_theme.staged_theme()
                self.assertEqual((destination / 'logo.png').read_bytes(), b'customized')

    def test_pinned_legacy_versions_are_recognized_and_tampering_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, destination = root / 'source', root / 'destination'
            source.mkdir()
            destination.mkdir()
            (source / 'logo.png').write_bytes(b'current')
            manifests = [root / 'first.json', root / 'second.json', root / 'third.json']
            contents = (b'old-v1', b'old-v2', b'old-v3')
            for path, data in zip(manifests, contents):
                path.write_text(json.dumps({'logo.png': hashlib.sha256(data).hexdigest()}))
            hashes = [hashlib.sha256(path.read_bytes()).hexdigest() for path in manifests]
            with patch.object(boot_theme, 'SOURCE', source), patch.object(boot_theme, 'DEST', destination), \
                 patch.object(boot_theme, 'ASSETS', {'logo.png'}), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST', manifests[0]), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST_SHA256', hashes[0]), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST_V2', manifests[1]), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST_V2_SHA256', hashes[1]), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST_V3', manifests[2]), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST_V3_SHA256', hashes[2]):
                for data in contents:
                    (destination / 'logo.png').write_bytes(data)
                    self.assertEqual(boot_theme.theme_state(), 'previous-known')
                (destination / 'logo.png').write_bytes(contents[1] + b' user edit')
                self.assertEqual(boot_theme.theme_state(), 'unrecognized')
                manifests[1].write_text('{}')
                with self.assertRaisesRegex(boot_theme.BootError, 'manifest is missing or invalid'):
                    boot_theme.theme_state()

    def test_rejects_tampered_legacy_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, destination, manifest = root / 'source', root / 'destination', root / 'legacy.json'
            source.mkdir()
            destination.mkdir()
            (source / 'logo.png').write_bytes(b'current')
            (destination / 'logo.png').write_bytes(b'legacy')
            manifest.write_text('{}')
            with patch.object(boot_theme, 'SOURCE', source), patch.object(boot_theme, 'DEST', destination), \
                 patch.object(boot_theme, 'ASSETS', {'logo.png'}), \
                 patch.object(boot_theme, 'LEGACY_MANIFEST', manifest):
                with self.assertRaisesRegex(boot_theme.BootError, 'manifest is missing or invalid'):
                    boot_theme.theme_state()

    def test_migration_and_rollback_restore_previous_theme(self):
        with migration_fixture() as (_, _, backups, config, _, destination, image):
            boot_theme.apply('part')
            self.assertEqual((destination / 'logo.png').read_bytes(), b'new-logo')
            self.assertEqual(image.read_bytes(), b'new-efi')
            record = json.loads(next(backups.glob('*/status.json')).read_text())
            self.assertEqual(record['status'], 'applied')
            self.assertTrue((destination.parent / record['migration']['stage'] / 'logo.png').is_file())
            boot_theme.rollback('part')
            self.assertEqual((destination / 'logo.png').read_bytes(), b'old-logo')
            self.assertEqual(image.read_bytes(), b'old-efi')
            self.assertEqual(config.read_bytes(), b'old-config')
            self.assertEqual(json.loads(next(backups.glob('*/status.json')).read_text())['status'], 'restored')

    def test_migration_rollback_rejects_later_theme_or_efi_edits(self):
        for modified in ('theme', 'efi', 'config', 'mode'):
            with self.subTest(modified=modified), migration_fixture() as (_, _, _, config, _, destination, image):
                boot_theme.apply('part')
                if modified == 'theme':
                    (destination / 'logo.png').write_bytes(b'user-theme-edit')
                elif modified == 'efi':
                    image.write_bytes(b'user-efi-edit')
                elif modified == 'config':
                    config.write_bytes(b'user-config-edit')
                else:
                    (destination / 'logo.png').chmod(0o600)
                expected_theme = (destination / 'logo.png').read_bytes()
                expected_efi = image.read_bytes()
                with self.assertRaises(boot_theme.BootError):
                    boot_theme.rollback('part')
                self.assertEqual((destination / 'logo.png').read_bytes(), expected_theme)
                self.assertEqual(image.read_bytes(), expected_efi)

    def test_rollback_allows_existing_random_seed_rotation_without_overwriting_it(self):
        with migration_fixture() as (_, esp, _, _, _, destination, _):
            (esp / 'loader').mkdir()
            seed = esp / 'loader/random-seed'
            seed.write_bytes(b'old-seed')
            boot_theme.apply('part')
            seed.write_bytes(b'rotated-seed')
            boot_theme.rollback('part')
            self.assertEqual(seed.read_bytes(), b'rotated-seed')
            self.assertEqual((destination / 'logo.png').read_bytes(), b'old-logo')

    def test_rollback_rejects_random_seed_removal(self):
        with migration_fixture() as (_, esp, _, _, _, _, _):
            (esp / 'loader').mkdir()
            seed = esp / 'loader/random-seed'
            seed.write_bytes(b'old-seed')
            boot_theme.apply('part')
            seed.unlink()
            with self.assertRaisesRegex(boot_theme.BootError, 'EFI files changed'):
                boot_theme.rollback('part')

    def test_migration_failed_rebuild_restores_previous_theme_and_efi(self):
        with migration_fixture(rebuild_failure=True) as (_, _, backups, config, _, destination, image):
            with redirect_stderr(io.StringIO()), self.assertRaises(subprocess.CalledProcessError):
                boot_theme.apply('part')
            self.assertEqual((destination / 'logo.png').read_bytes(), b'old-logo')
            self.assertEqual(image.read_bytes(), b'old-efi')
            self.assertEqual(config.read_bytes(), b'old-config')
            self.assertEqual(json.loads(next(backups.glob('*/status.json')).read_text())['status'], 'restored')

    def test_failed_rebuild_does_not_restore_an_old_random_seed(self):
        with migration_fixture(rebuild_failure=True) as (_, esp, _, _, _, _, image):
            (esp / 'loader').mkdir()
            seed = esp / 'loader/random-seed'
            seed.write_bytes(b'old-seed')
            original = boot_theme.cmd.side_effect
            def rotate_seed(*args, **kwargs):
                if args[0] == 'limine-mkinitcpio':
                    seed.write_bytes(b'new-seed')
                return original(*args, **kwargs)
            boot_theme.cmd.side_effect = rotate_seed
            with redirect_stderr(io.StringIO()), self.assertRaises(subprocess.CalledProcessError):
                boot_theme.apply('part')
            self.assertEqual(seed.read_bytes(), b'new-seed')
            self.assertEqual(image.read_bytes(), b'old-efi')

    @unittest.skipUnless(hasattr(os, 'fork'), 'requires POSIX process isolation')
    def test_migration_interrupted_after_exchange_can_roll_back(self):
        with migration_fixture() as (_, _, backups, _, _, destination, image):
            original_exchange = boot_theme.exchange_directories
            pid = os.fork()
            if pid == 0:
                def stop_after_exchange(first, second):
                    original_exchange(first, second)
                    os._exit(99)
                boot_theme.exchange_directories = stop_after_exchange
                boot_theme.apply('part')
                os._exit(1)
            _, status = os.waitpid(pid, 0)
            self.assertTrue(os.WIFEXITED(status))
            self.assertEqual(os.WEXITSTATUS(status), 99)
            self.assertEqual(json.loads(next(backups.glob('*/status.json')).read_text())['status'], 'pending')
            self.assertEqual((destination / 'logo.png').read_bytes(), b'new-logo')
            self.assertEqual(image.read_bytes(), b'old-efi')
            boot_theme.rollback('part')
            self.assertEqual((destination / 'logo.png').read_bytes(), b'old-logo')
            self.assertEqual(image.read_bytes(), b'old-efi')

    @unittest.skipUnless(hasattr(os, 'fork'), 'requires POSIX process isolation')
    def test_interrupted_rebuild_does_not_overwrite_unverified_efi(self):
        with migration_fixture() as (_, _, backups, _, _, destination, image):
            original_cmd = boot_theme.cmd
            pid = os.fork()
            if pid == 0:
                def stop_during_rebuild(*args, **kwargs):
                    if args[0] == 'limine-mkinitcpio':
                        image.write_bytes(b'partial-efi')
                        os._exit(98)
                    return original_cmd(*args, **kwargs)
                boot_theme.cmd = stop_during_rebuild
                boot_theme.apply('part')
                os._exit(1)
            _, status = os.waitpid(pid, 0)
            self.assertEqual(os.WEXITSTATUS(status), 98)
            self.assertEqual(json.loads(next(backups.glob('*/status.json')).read_text())['status'], 'pending')
            with self.assertRaisesRegex(boot_theme.BootError, 'EFI files changed'):
                boot_theme.rollback('part')
            self.assertEqual(image.read_bytes(), b'partial-efi')
            self.assertEqual((destination / 'logo.png').read_bytes(), b'new-logo')

    @unittest.skipUnless(hasattr(os, 'fork'), 'requires POSIX process isolation')
    def test_interrupted_before_exchange_can_roll_back(self):
        with migration_fixture() as (_, _, backups, _, _, destination, image):
            pid = os.fork()
            if pid == 0:
                boot_theme.exchange_directories = lambda *args: os._exit(99)
                boot_theme.apply('part')
                os._exit(1)
            _, status = os.waitpid(pid, 0)
            self.assertEqual(os.WEXITSTATUS(status), 99)
            self.assertEqual(json.loads(next(backups.glob('*/status.json')).read_text())['status'], 'pending')
            boot_theme.rollback('part')
            self.assertEqual((destination / 'logo.png').read_bytes(), b'old-logo')
            self.assertEqual(image.read_bytes(), b'old-efi')

    def test_existing_modified_theme_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, destination = root / 'source', root / 'destination'
            source.mkdir()
            destination.mkdir()
            (source / 'logo.png').write_bytes(b'current release')
            (destination / 'logo.png').write_bytes(b'user modified')
            with patch.object(boot_theme, 'SOURCE', source), patch.object(boot_theme, 'DEST', destination), \
                 patch.object(boot_theme, 'ASSETS', {'logo.png'}):
                with self.assertRaises(boot_theme.BootError):
                    boot_theme.staged_theme()
                self.assertEqual((destination / 'logo.png').read_bytes(), b'user modified')

    def test_failed_rebuild_restores_config_and_efi_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            esp, backups, config = root / 'esp', root / 'backups', root / 'plymouthd.conf'
            esp.mkdir()
            backups.mkdir()
            image = esp / 'kernel.efi'
            extra = esp / 'new-rebuild-file.efi'
            image.write_bytes(b'original-efi')
            config.write_text('original config')
            def fake_cmd(*args, capture=False):
                if args[:1] == ('plymouth-set-default-theme',):
                    if len(args) == 1:
                        return 'omarchy\n'
                    config.write_text('modified config')
                    return None
                if args[:1] == ('limine-mkinitcpio',):
                    image.write_bytes(b'partial-rebuild')
                    extra.write_bytes(b'new-file')
                    raise subprocess.CalledProcessError(1, args)
                if args[:1] in (('tar',), ('sync',)):
                    return subprocess.run(args, check=True, text=True, capture_output=capture).stdout
                raise AssertionError(f'Unexpected command: {args}')
            warning = io.StringIO()
            with redirect_stderr(warning), patch.object(boot_theme, 'ESP', esp), patch.object(boot_theme, 'BACKUPS', backups), \
                 patch.object(boot_theme, 'CONFIG', config), patch.object(boot_theme, 'cmd', side_effect=fake_cmd), \
                 patch.object(boot_theme, 'theme_state', return_value='missing'), \
                 patch.object(boot_theme, 'staged_theme'), patch.object(boot_theme, 'validate_image'), \
                 patch.object(boot_theme, 'preflight', return_value='test-partition'):
                with self.assertRaises(subprocess.CalledProcessError):
                    boot_theme.apply('test-partition')
            self.assertEqual(config.read_text(), 'original config')
            self.assertEqual(image.read_bytes(), b'original-efi')
            # Extraction restores saved paths but intentionally does not delete
            # files created after the backup; the installer must warn about this.
            self.assertEqual(extra.read_bytes(), b'new-file')
            self.assertIn('may remain', warning.getvalue())
            journals = list(backups.glob('*/status.json'))
            self.assertEqual(len(journals), 1)
            self.assertEqual(json.loads(journals[0].read_text())['status'], 'restored')

    def test_identical_existing_theme_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, destination = root / 'source', root / 'destination'
            source.mkdir()
            destination.mkdir()
            (source / 'logo.png').write_bytes(b'same')
            (destination / 'logo.png').write_bytes(b'same')
            with patch.object(boot_theme, 'SOURCE', source), patch.object(boot_theme, 'DEST', destination), \
                 patch.object(boot_theme, 'ASSETS', {'logo.png'}):
                boot_theme.staged_theme()
                self.assertEqual((destination / 'logo.png').read_bytes(), b'same')


if __name__ == '__main__':
    unittest.main()
