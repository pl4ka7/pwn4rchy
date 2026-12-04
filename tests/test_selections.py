import argparse
from contextlib import nullcontext, redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import common
import install
import pwn
import selection


class SelectionTests(unittest.TestCase):
    def test_selection_capacity_is_rechecked_after_acquiring_lock(self):
        full = [f'old-{number:04d}' for number in range(1024)]
        with patch.object(pwn, 'omarchy_check'), \
             patch.object(pwn, 'read_selection', side_effect=[None, full]), \
             patch.object(pwn, 'locked', return_value=nullcontext()), \
             patch.object(pwn, 'install_packages') as packages:
            with self.assertRaisesRegex(common.PwnError, 'Too many recorded'):
                pwn.install(argparse.Namespace(items=['nmap'], dry_run=False))
            packages.assert_not_called()

    def test_full_selection_record_blocks_both_installers_before_changes(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(selection, 'FILE', Path(tmp) / 'selected-items.json'):
            items = [f'old-{number:04d}' for number in range(1024)]
            selection.FILE.write_text(json.dumps({'version': 1, 'items': items}))
            original = selection.FILE.read_bytes()
            with patch.object(pwn, 'omarchy_check'), patch.object(pwn, 'install_packages') as packages:
                for dry_run in (True, False):
                    with self.subTest(dry_run=dry_run), self.assertRaisesRegex(common.PwnError, 'Too many recorded'):
                        pwn.install(argparse.Namespace(items=['nmap'], dry_run=dry_run))
                packages.assert_not_called()
            with patch.object(install, 'reject_root'), patch.object(install, 'omarchy_check'), \
                 patch.object(install, 'install_packages') as packages, \
                 patch.object(install, 'build_plan') as build_plan, \
                 patch.object(sys, 'argv', ['install.py', '--custom', 'nmap']), \
                 patch('sys.stderr', new=io.StringIO()):
                self.assertEqual(install.main(), 1)
                packages.assert_not_called()
                build_plan.assert_not_called()
            self.assertEqual(selection.FILE.read_bytes(), original)

    def test_accumulation_is_idempotent_and_private(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(selection, 'FILE', Path(tmp)/'selected-items.json'):
            self.assertIsNone(selection.read_selection())
            selection.record_selection(['profile-web', 'nmap'])
            selection.record_selection(['nmap', 'profile-identity'])
            self.assertEqual(selection.read_selection(), ['nmap', 'profile-identity', 'profile-web'])
            before = selection.FILE.read_bytes()
            selection.record_selection(['profile-web'])
            self.assertEqual(selection.FILE.read_bytes(), before)
            self.assertEqual(selection.FILE.stat().st_mode & 0o777, 0o600)

    def test_existing_record_bytes_unchanged_when_no_new_selection(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(selection, 'FILE', Path(tmp)/'selected-items.json'):
            original = b'{"version": 1, "items": ["profile-web", "nmap"]}\n'
            selection.FILE.write_bytes(original)
            selection.record_selection(['nmap'])
            self.assertEqual(selection.FILE.read_bytes(), original)
            selection.record_selection(['nmap', 'profile-network'])
            self.assertEqual(selection.read_selection(), ['nmap', 'profile-network', 'profile-web'])

    def test_invalid_or_linked_record_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(selection, 'FILE', Path(tmp)/'selected-items.json'):
            selection.FILE.write_text('{"version":true,"items":[]}')
            before = selection.FILE.read_bytes()
            with self.assertRaises(common.PwnError):
                selection.record_selection(['nmap'])
            self.assertEqual(selection.FILE.read_bytes(), before)
            selection.FILE.unlink()
            target = Path(tmp)/'personal'
            target.write_text('personal')
            selection.FILE.symlink_to(target)
            with self.assertRaises(common.PwnError):
                selection.read_selection()
            self.assertEqual(target.read_text(), 'personal')

    def test_failed_install_never_records_selection(self):
        with patch.object(pwn, 'omarchy_check'), patch.object(pwn, 'read_selection', return_value=None), \
             patch.object(pwn, 'locked', return_value=nullcontext()), patch.object(pwn, 'package_plan', return_value=[]), \
             patch.object(pwn, 'install_packages', side_effect=common.PwnError('failed')), \
             patch.object(pwn, 'record_selection') as record:
            with self.assertRaises(common.PwnError):
                pwn.install(argparse.Namespace(items=['nmap'], dry_run=False))
            record.assert_not_called()

    def test_upgrade_uses_local_source_and_preserves_recorded_selections(self):
        with tempfile.TemporaryDirectory(prefix='pwn source ') as tmp:
            root = Path(tmp)
            (root/'omarchy').mkdir()
            (root/'install.sh').write_text('#!/bin/sh\nexit 0\n')
            (root/'install.sh').chmod(0o755)
            (root/'omarchy/catalog.json').write_text(json.dumps({'tools':{'nmap':{}}, 'profiles':{'profile-web':{}}, 'categories':{}}))
            with patch.object(pwn, 'read_selection', return_value=['nmap', 'profile-web']), \
                 patch.object(pwn, 'run', return_value=0) as run, redirect_stdout(io.StringIO()):
                self.assertEqual(pwn.upgrade(argparse.Namespace(source=str(root), dry_run=True)), 0)
            run.assert_called_once_with([str(root/'install.sh'), '--no-keybinding', '--no-bar',
                                         '--custom', 'nmap', 'profile-web', '--dry-run'])
            with patch.object(pwn, 'read_selection', return_value=['profile-missing']), \
                 patch.object(pwn, 'run') as run:
                with self.assertRaisesRegex(common.PwnError, 'profile-missing'):
                    pwn.upgrade(argparse.Namespace(source=str(root), dry_run=False))
                run.assert_not_called()

    def test_upgrade_can_skip_removed_selections_without_deleting_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'omarchy').mkdir()
            (root/'install.sh').write_text('#!/bin/sh\nexit 0\n')
            (root/'install.sh').chmod(0o755)
            (root/'omarchy/catalog.json').write_text(json.dumps({'tools': {'nmap': {}}, 'profiles': {}, 'categories': {}}))
            with patch.object(selection, 'FILE', root/'selected-items.json'):
                selection.record_selection(['nmap', 'profile-missing', 'artex'])
                original = selection.FILE.read_bytes()
                with patch.object(pwn, 'read_selection', side_effect=selection.read_selection), \
                     patch.object(pwn, 'run', return_value=0) as run, redirect_stdout(io.StringIO()) as output:
                    pwn.upgrade(argparse.Namespace(source=str(root), dry_run=True, skip_unavailable=True))
                self.assertIn('profile-missing', output.getvalue())
                self.assertIn('artex', output.getvalue())
                self.assertEqual(selection.FILE.read_bytes(), original)
                self.assertEqual(run.call_args.args[0], [str(root/'install.sh'), '--no-keybinding', '--no-bar',
                                                        '--custom', 'nmap', '--dry-run'])
                with patch.object(pwn, 'read_selection', return_value=['profile-missing']), \
                     patch.object(pwn, 'run', return_value=0) as run, redirect_stdout(io.StringIO()) as output:
                    pwn.upgrade(argparse.Namespace(source=str(root), dry_run=True, skip_unavailable=True))
                self.assertIn('only desktop files', output.getvalue())
                self.assertIn('--desktop-only', run.call_args.args[0])

    def test_upgrade_without_history_limits_itself_to_desktop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'omarchy').mkdir()
            (root/'install.sh').write_text('#!/bin/sh\n')
            (root/'install.sh').chmod(0o755)
            (root/'omarchy/catalog.json').write_text(json.dumps({'tools':{}, 'profiles':{}, 'categories':{}}))
            with patch.object(pwn, 'read_selection', return_value=None), \
                 patch.object(pwn, 'run', return_value=0) as run, redirect_stdout(io.StringIO()) as output:
                pwn.upgrade(argparse.Namespace(source=str(root), dry_run=True))
            self.assertIn('No selection history', output.getvalue())
            self.assertIn('--desktop-only', run.call_args.args[0])

    def test_explicit_skip_preserves_history_and_other_selections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'omarchy').mkdir()
            (root / 'install.sh').write_text('#!/bin/sh\nexit 0\n')
            (root / 'install.sh').chmod(0o755)
            (root / 'omarchy/catalog.json').write_text(json.dumps({
                'tools': {'artex': {}, 'nmap': {}}, 'profiles': {}, 'categories': {}}))
            with patch.object(selection, 'FILE', root / 'selected-items.json'):
                selection.record_selection(['artex', 'nmap'])
                original = selection.FILE.read_bytes()
                args = argparse.Namespace(source=str(root), dry_run=True, skip_selection=['artex'])
                with patch.object(pwn, 'read_selection', side_effect=selection.read_selection), \
                     patch.object(pwn, 'run', return_value=0) as run, redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(pwn.upgrade(args), 0)
                self.assertIn('explicitly skipped', output.getvalue())
                self.assertEqual(run.call_args.args[0], [str(root / 'install.sh'), '--no-keybinding', '--no-bar',
                                                       '--custom', 'nmap', '--dry-run'])
                self.assertEqual(selection.FILE.read_bytes(), original)
                args.skip_selection = ['typo']
                with patch.object(pwn, 'read_selection', side_effect=selection.read_selection), \
                     patch.object(pwn, 'run') as run, self.assertRaisesRegex(common.PwnError, 'typo'):
                    pwn.upgrade(args)
                run.assert_not_called()
                self.assertEqual(selection.FILE.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
