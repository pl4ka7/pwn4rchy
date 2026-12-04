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
import pwn


class AflCheckTests(unittest.TestCase):
    def test_native_fallback_is_reported_without_changing_user_environment(self):
        calls = []
        def compile_fixture(command, **kwargs):
            calls.append((command, kwargs))
            if kwargs['env'].get('AFL_LLVM_INSTRUMENT') == 'NATIVE':
                Path(command[-1]).touch()
                return subprocess.CompletedProcess(command, 0, '', '')
            return subprocess.CompletedProcess(command, 1, '', 'synthetic compiler error')
        with patch.object(pwn.shutil, 'which', return_value='/usr/bin/afl-cc'), \
             patch.object(pwn.subprocess, 'run', side_effect=compile_fixture), \
             redirect_stdout(StringIO()) as output:
            self.assertEqual(pwn.afl_check(argparse.Namespace()), 1)
        self.assertIn('Default instrumentation: failed', output.getvalue())
        self.assertIn('Native instrumentation: compiled', output.getvalue())
        self.assertIn('AFL_LLVM_INSTRUMENT=NATIVE', output.getvalue())
        self.assertNotIn('AFL_LLVM_INSTRUMENT', calls[0][1]['env'])
        self.assertEqual(calls[1][1]['env']['AFL_LLVM_INSTRUMENT'], 'NATIVE')
        self.assertFalse(Path(calls[0][0][1]).exists())

    def test_missing_compiler_is_reported(self):
        with patch.object(pwn.shutil, 'which', return_value=None):
            with self.assertRaisesRegex(common.PwnError, 'afl-cc is unavailable'):
                pwn.afl_check(argparse.Namespace())

if __name__ == '__main__':
    unittest.main()
