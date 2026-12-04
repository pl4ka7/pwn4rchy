import argparse
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import shlex
from subprocess import CompletedProcess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import pwn
from common import PwnError


class RemoteDesktopTests(unittest.TestCase):
    def test_service_uses_private_socket_and_ignores_user_config(self):
        unit = (Path(__file__).resolve().parents[1] / 'desktop/pwn4rchy-remote-desktop.service').read_text()
        line = next(line for line in unit.splitlines() if line.startswith('ExecStart='))
        command = shlex.split(line.split('=', 1)[1])
        self.assertEqual(command[-1], 'unix:%t/pwn4rchy-remote/vnc.sock')
        self.assertEqual(command[command.index('-C') + 1], '/dev/null')
        self.assertIn('UMask=0077', unit)
        self.assertIn('RuntimeDirectory=pwn4rchy-remote', unit)
        self.assertIn('RuntimeDirectoryMode=0700', unit)
        self.assertNotIn('[Install]', unit)

    def test_preexisting_socket_path_is_preserved(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name) / 'pwn4rchy-remote'
            directory.mkdir()
            path = directory / 'vnc.sock'
            path.write_text('personal file')
            env = CompletedProcess([], 0, 'WAYLAND_DISPLAY=wayland-1\n', '')
            inactive = CompletedProcess([], 3, 'inactive\n', '')
            with patch.dict(os.environ, {'XDG_RUNTIME_DIR': name}), patch.object(pwn, 'check_program'), \
                 patch.object(pwn, 'probe', side_effect=[env, inactive]), \
                 patch.object(pwn, 'service_action') as service:
                with self.assertRaisesRegex(PwnError, 'already exists'):
                    pwn.remote(argparse.Namespace(action='start'))
                service.assert_not_called()
            self.assertEqual(path.read_text(), 'personal file')

    def test_insecure_runtime_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            Path(name).chmod(0o755)
            with patch.dict(os.environ, {'XDG_RUNTIME_DIR': name}), patch.object(pwn, 'check_program'), \
                 patch.object(pwn, 'service_action') as service:
                with self.assertRaisesRegex(PwnError, 'inaccessible to other users'):
                    pwn.remote(argparse.Namespace(action='start'))
                service.assert_not_called()

    def test_legacy_running_service_requires_restart(self):
        env = CompletedProcess([], 0, 'WAYLAND_DISPLAY=wayland-1\n', '')
        active = CompletedProcess([], 0, 'active\n', '')
        with tempfile.TemporaryDirectory() as name, patch.dict(os.environ, {'XDG_RUNTIME_DIR': name}), \
             patch.object(pwn, 'check_program'), patch.object(pwn, 'probe', side_effect=[env, active]), \
             patch.object(pwn, 'remote_socket_ready', return_value=False), \
             patch.object(pwn, 'service_action') as service:
            with self.assertRaisesRegex(PwnError, 'stop and restart'):
                pwn.remote(argparse.Namespace(action='start'))
            service.assert_not_called()

    def test_start_requires_authenticated_tunnel(self):
        env = CompletedProcess([], 0, 'WAYLAND_DISPLAY=wayland-1\n', '')
        inactive = CompletedProcess([], 3, 'inactive\n', '')
        output = StringIO()
        def start_after_warning(*_args):
            self.assertIn('authenticated SSH tunnel', output.getvalue())
            return 1
        with tempfile.TemporaryDirectory() as name, patch.dict(os.environ, {'XDG_RUNTIME_DIR': name}), \
             patch.object(pwn, 'check_program'), patch.object(pwn, 'probe', side_effect=[env, inactive]), \
             patch.object(pwn, 'service_action', side_effect=start_after_warning), redirect_stdout(output):
            self.assertEqual(pwn.remote(argparse.Namespace(action='start')), 1)


if __name__ == '__main__':
    unittest.main()
