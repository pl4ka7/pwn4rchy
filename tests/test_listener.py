import argparse
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import common
import desktop
import pwn


class ListenerTests(unittest.TestCase):
    def test_local_listener_uses_explicit_address_and_port(self):
        args = argparse.Namespace(port='8123', bind='127.0.0.1')
        with patch.object(pwn, 'check_program'), patch.object(pwn, 'run', return_value=0) as run, \
             redirect_stdout(StringIO()):
            self.assertEqual(pwn.listener(args), 0)
            run.assert_called_once_with(['/usr/bin/bash', str(pwn.HERE / 'listener.sh'), '8123', '127.0.0.1'])
        self.assertIn('listener', desktop.menu_rows({})['pwn4rchy.network.listener']['action'])

    def test_nonloopback_requires_confirmation(self):
        args = argparse.Namespace(port='8000', bind='0.0.0.0')
        with patch.object(pwn.sys.stdin, 'isatty', return_value=False), \
             patch.object(pwn, 'run') as run, self.assertRaises(common.PwnError):
            pwn.listener(args)
        run.assert_not_called()
        with patch.object(pwn.sys.stdin, 'isatty', return_value=True), patch('builtins.input', return_value='no'), \
             patch.object(pwn, 'run') as run, redirect_stdout(StringIO()):
            self.assertEqual(pwn.listener(args), 0)
            run.assert_not_called()
        with patch.object(pwn.sys.stdin, 'isatty', return_value=True), patch('builtins.input', return_value='listen'), \
             patch.object(pwn, 'check_program'), patch.object(pwn, 'run', return_value=0) as run, \
             redirect_stdout(StringIO()):
            self.assertEqual(pwn.listener(args), 0)
            run.assert_called_once_with(['/usr/bin/bash', str(pwn.HERE / 'listener.sh'), '8000', '0.0.0.0'])

    def test_invalid_inputs_and_ipv6(self):
        with patch.object(pwn, 'run') as run:
            for port, bind in [('0', '127.0.0.1'), ('65536', '127.0.0.1'), ('１２３', '127.0.0.1'), ('1', 'bad')]:
                with self.subTest(port=port, bind=bind), self.assertRaises(common.PwnError):
                    pwn.listener(argparse.Namespace(port=port, bind=bind))
            run.assert_not_called()
        with patch.object(pwn, 'check_program'), patch.object(pwn, 'run', return_value=0) as run, redirect_stdout(StringIO()):
            self.assertEqual(pwn.listener(argparse.Namespace(port='8000', bind='::1')), 0)
            run.assert_called_once_with(['/usr/bin/bash', str(pwn.HERE / 'listener.sh'), '8000', '::1'])


if __name__ == '__main__':
    unittest.main()
