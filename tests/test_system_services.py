import argparse
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import common
import desktop
import pwn


class SystemServicesTests(unittest.TestCase):
    def test_native_menu_exposes_only_fixed_service_operations(self):
        rows = desktop.menu_rows({})
        for key, (_, package, _) in common.SYSTEM_SERVICES.items():
            for action in ('status', 'start', 'stop', 'restart'):
                row = rows[f'pwn4rchy.system-services.{key}.{action}']
                self.assertIn(f'system-service {action} {key}', row['action'])
                self.assertEqual(row['when'], f'omarchy-pkg-present {package}')
        self.assertNotIn('pwn4rchy.system-services.beef', rows)

    def test_status_is_read_only_and_missing_unit_is_rejected(self):
        args = argparse.Namespace(name='ssh', action='status')
        with patch.object(pwn, 'installed_packages', return_value={'openssh'}), \
             patch.object(pwn, 'probe', return_value=subprocess.CompletedProcess([], 0, 'loaded\n', '')), \
             patch.object(pwn, 'run', return_value=3) as run:
            self.assertEqual(pwn.system_service(args), 3)
            run.assert_called_once_with(['/usr/bin/systemctl', 'status', '--no-pager', 'sshd.service'])
        with patch.object(pwn, 'installed_packages', return_value={'openssh'}), \
             patch.object(pwn, 'probe', return_value=subprocess.CompletedProcess([], 0, 'not-found\n', '')), \
             patch.object(pwn, 'run') as run, self.assertRaises(common.PwnError):
            pwn.system_service(args)
        run.assert_not_called()

    def test_start_requires_interactive_explicit_confirmation(self):
        args = argparse.Namespace(name='ssh', action='start')
        with patch.object(pwn, 'installed_packages', return_value={'openssh'}), \
             patch.object(pwn, 'probe', return_value=subprocess.CompletedProcess([], 0, 'loaded\n', '')), \
             patch.object(pwn.sys.stdin, 'isatty', return_value=True), patch.object(pwn, 'check_program'), \
             patch.object(pwn, 'run', return_value=0) as run, redirect_stdout(StringIO()):
            with patch('builtins.input', return_value='no'):
                self.assertEqual(pwn.system_service(args), 0)
                run.assert_not_called()
            with patch('builtins.input', return_value='start'):
                self.assertEqual(pwn.system_service(args), 0)
                run.assert_called_once_with(['/usr/bin/sudo', '--', '/usr/bin/systemctl', 'start', 'sshd.service'])
        with patch.object(pwn, 'installed_packages', return_value={'openssh'}), \
             patch.object(pwn, 'probe', return_value=subprocess.CompletedProcess([], 0, 'loaded\n', '')), \
             patch.object(pwn.sys.stdin, 'isatty', return_value=False), self.assertRaises(common.PwnError):
            pwn.system_service(args)


if __name__ == '__main__':
    unittest.main()
