import argparse
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import common
import desktop
import pwn


class FileServerTests(unittest.TestCase):
    def test_peass_shortcuts_require_their_preexisting_directories(self):
        rows = desktop.menu_rows({})
        for variant, directory in [('linpeas', 'linux'), ('winpeas', 'windows')]:
            path = '/usr/share/peass-ng/' + directory
            row = rows['pwn4rchy.training.serve-' + variant]
            self.assertEqual(row['when'], 'test -d ' + path)
            self.assertIn('file-server ' + path, row['action'])

    def test_loopback_passes_directory_and_port_without_shell(self):
        with tempfile.TemporaryDirectory(prefix='pwn share ') as name, \
             patch.object(pwn, 'run', return_value=0) as run, redirect_stdout(StringIO()):
            args = argparse.Namespace(directory=name, bind='127.0.0.1', port=8123)
            self.assertEqual(pwn.file_server(args), 0)
            run.assert_called_once_with(['/usr/bin/bash', str(pwn.HERE / 'file-server.sh'), name, '8123', '127.0.0.1'])
        self.assertIn('file-server', desktop.menu_rows({})['pwn4rchy.training.file-server']['action'])

    def test_network_binding_requires_explicit_interactive_confirmation(self):
        with tempfile.TemporaryDirectory() as name:
            args = argparse.Namespace(directory=name, bind='0.0.0.0', port=8000)
            with patch.object(pwn.sys.stdin, 'isatty', return_value=False), \
                 patch.object(pwn, 'run') as run, self.assertRaises(common.PwnError):
                pwn.file_server(args)
            run.assert_not_called()
            with patch.object(pwn.sys.stdin, 'isatty', return_value=True), \
                 patch('builtins.input', return_value='no'), patch.object(pwn, 'run') as run, \
                 redirect_stdout(StringIO()) as output:
                self.assertEqual(pwn.file_server(args), 0)
                self.assertIn('no authentication', output.getvalue())
                self.assertIn('follows symbolic links', output.getvalue())
                run.assert_not_called()
            with patch.object(pwn.sys.stdin, 'isatty', return_value=True), \
                 patch('builtins.input', return_value='serve'), patch.object(pwn, 'run', return_value=0) as run, \
                 redirect_stdout(StringIO()):
                self.assertEqual(pwn.file_server(args), 0)
                self.assertEqual(run.call_args.args[0][-1], '0.0.0.0')

    def test_invalid_port_or_address_never_runs_server(self):
        with tempfile.TemporaryDirectory() as name, patch.object(pwn, 'run') as run:
            for bind, port in [('invalid-host', 8000), ('127.0.0.1', 0), ('127.0.0.1', 65536)]:
                with self.subTest(bind=bind, port=port), self.assertRaises(common.PwnError):
                    pwn.file_server(argparse.Namespace(directory=name, bind=bind, port=port))
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
