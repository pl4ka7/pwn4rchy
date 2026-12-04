from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import transaction
from common import PwnError


class TransactionTests(unittest.TestCase):
    def test_apply_and_rollback_restore_bytes_and_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(transaction, 'STATE', root / 'state'):
                existing, created = root / 'existing', root / 'created'
                existing.write_bytes(b'original')
                existing.chmod(0o640)
                plan = transaction.FilePlan()
                plan.add(existing, b'updated', mode=0o600)
                plan.add(created, b'new', mode=0o644)
                plan.apply()
                self.assertEqual(existing.read_bytes(), b'updated')
                self.assertEqual(created.read_bytes(), b'new')
                transaction.rollback()
                self.assertEqual(existing.read_bytes(), b'original')
                self.assertEqual(existing.stat().st_mode & 0o777, 0o640)
                self.assertFalse(created.exists())
                self.assertEqual(next(transaction.journals())[1]['status'], 'restored')

    def test_later_edit_prevents_all_restore_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(transaction, 'STATE', root / 'state'):
                one, two = root / 'one', root / 'two'
                one.write_bytes(b'one-before')
                two.write_bytes(b'two-before')
                plan = transaction.FilePlan()
                plan.add(one, b'one-installed')
                plan.add(two, b'two-installed')
                plan.apply()
                two.write_bytes(b'user-changed')
                with self.assertRaises(PwnError):
                    transaction.rollback()
                self.assertEqual(one.read_bytes(), b'one-installed')
                self.assertEqual(two.read_bytes(), b'user-changed')

    def test_edit_after_conflict_scan_is_preserved_and_retry_can_finish(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(transaction, 'STATE', root / 'state'):
                one, two = root / 'one', root / 'two'
                one.write_bytes(b'one-before')
                two.write_bytes(b'two-before')
                plan = transaction.FilePlan()
                plan.add(one, b'one-installed')
                plan.add(two, b'two-installed')
                plan.apply()
                actual_signature = transaction.signature_at
                calls = []

                def edit_before_restore(path):
                    calls.append(path)
                    if len(calls) == 4:
                        self.assertEqual(path, one)
                        one.write_bytes(b'user-changed')
                    return actual_signature(path)

                with patch.object(transaction, 'signature_at', side_effect=edit_before_restore):
                    with self.assertRaisesRegex(PwnError, 'concurrent edit'):
                        transaction.rollback()
                self.assertEqual(one.read_bytes(), b'user-changed')
                self.assertEqual(two.read_bytes(), b'two-before')
                self.assertEqual(next(transaction.journals())[1]['status'], 'applied')
                one.write_bytes(b'one-installed')
                transaction.rollback()
                self.assertEqual(one.read_bytes(), b'one-before')
                self.assertEqual(two.read_bytes(), b'two-before')
                self.assertEqual(next(transaction.journals())[1]['status'], 'restored')

    @unittest.skipUnless(hasattr(os, 'fork'), 'requires POSIX process isolation')
    def test_hard_exit_after_partial_or_final_write_can_be_recovered(self):
        # A hard process exit bypasses the installer's exception handler,
        # leaving the on-disk pending journal for the next invocation.
        for interrupt_at in (1, 2):
            with self.subTest(interrupt_at=interrupt_at), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with patch.object(transaction, 'STATE', root / 'state'):
                    existing, created = root / 'existing', root / 'created'
                    existing.write_bytes(b'original')
                    existing.chmod(0o640)
                    plan = transaction.FilePlan()
                    plan.add(existing, b'updated', mode=0o600)
                    plan.add(created, b'new', mode=0o644)
                    pid = os.fork()
                    if pid == 0:
                        write = transaction.atomic_write
                        targets = {existing, created}
                        count = [0]
                        def stop_after_write(path, data, mode):
                            write(path, data, mode)
                            if path in targets:
                                count[0] += 1
                                if count[0] == interrupt_at:
                                    os._exit(99)
                        transaction.atomic_write = stop_after_write
                        plan.apply()
                        os._exit(1)
                    _, status = os.waitpid(pid, 0)
                    self.assertTrue(os.WIFEXITED(status))
                    self.assertEqual(os.WEXITSTATUS(status), 99)
                    self.assertEqual(next(transaction.journals())[1]['status'], 'pending')
                    transaction.rollback()
                    self.assertEqual(existing.read_bytes(), b'original')
                    self.assertEqual(existing.stat().st_mode & 0o777, 0o640)
                    self.assertFalse(created.exists())
                    self.assertEqual(next(transaction.journals())[1]['status'], 'restored')

    def test_failed_install_restores_prior_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(transaction, 'STATE', root / 'state'):
                one, two = root / 'one', root / 'two'
                one.write_bytes(b'before')
                plan = transaction.FilePlan()
                plan.add(one, b'installed')
                plan.add(two, b'created')
                actual_write = transaction.atomic_write
                def fail_second(path, data, mode):
                    if path == two:
                        raise OSError('simulated failure')
                    return actual_write(path, data, mode)
                with patch.object(transaction, 'atomic_write', side_effect=fail_second):
                    with self.assertRaises(OSError):
                        plan.apply()
                self.assertEqual(one.read_bytes(), b'before')
                self.assertFalse(two.exists())
                self.assertEqual(next(transaction.journals())[1]['status'], 'restored')

    def test_concurrent_personal_edit_leaves_recoverable_pending_journal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(transaction, 'STATE', root / 'state'):
                one, two = root / 'one', root / 'two'
                one.write_bytes(b'one-before')
                two.write_bytes(b'two-before')
                plan = transaction.FilePlan()
                plan.add(one, b'one-installed')
                plan.add(two, b'two-installed')
                actual_write = transaction.atomic_write

                def edit_during_apply(path, data, mode):
                    result = actual_write(path, data, mode)
                    if path == one:
                        two.write_bytes(b'personal concurrent edit')
                    return result

                with patch.object(transaction, 'atomic_write', side_effect=edit_during_apply):
                    with self.assertRaisesRegex(PwnError, 'installation may be partly applied'):
                        plan.apply()
                self.assertEqual(one.read_bytes(), b'one-installed')
                self.assertEqual(two.read_bytes(), b'personal concurrent edit')
                self.assertEqual(next(transaction.journals())[1]['status'], 'pending')
                # The user resolves the conflict independently; recovery can then complete.
                two.write_bytes(b'two-before')
                transaction.rollback()
                self.assertEqual(one.read_bytes(), b'one-before')
                self.assertEqual(two.read_bytes(), b'two-before')
                self.assertEqual(next(transaction.journals())[1]['status'], 'restored')


if __name__ == '__main__':
    unittest.main()
