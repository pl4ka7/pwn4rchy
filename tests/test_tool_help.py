import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import argparse
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'omarchy'))
import pwn


class ToolHelpTests(unittest.TestCase):
    def run_fixture(self, body, prefix=()):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            tool = path / 'fixture-tool'
            tool.write_text('#!/bin/sh\n' + body + '\n')
            tool.chmod(0o755)
            env = dict(os.environ, PATH=f'{path}:/usr/bin:/bin', FIXTURE_LOG=str(path / 'calls'))
            result = subprocess.run(['/usr/bin/bash', str(ROOT / 'omarchy/tool-help.sh'), 'fixture-tool', *prefix],
                                    env=env, text=True, capture_output=True, timeout=15)
            return result, (path / 'calls').read_text().splitlines()

    def test_flag_help_and_no_bare_execution(self):
        result, calls = self.run_fixture('printf "%s\\n" "$*" >> "$FIXTURE_LOG"\nprintf "Usage: fixture-tool [options]\\n"')
        self.assertEqual(result.returncode, 0)
        self.assertIn('Usage: fixture-tool', result.stdout)
        self.assertEqual(calls, ['--help'])

    def test_privilege_refusal_never_runs_sudo_or_bare(self):
        result, calls = self.run_fixture('printf "%s\\n" "$*" >> "$FIXTURE_LOG"\nprintf "must be root\\n"')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(calls, ['--help', '-h'])
        self.assertIn('requested privileges', result.stdout)

    def test_probe_preserves_fixed_arguments(self):
        result, calls = self.run_fixture('printf "%s\\n" "$@" >> "$FIXTURE_LOG"\nprintf "Usage: fixture-tool [options]\\n"', ('-m', 'module with spaces'))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(calls, ['-m', 'module with spaces', '--help'])
        self.assertIn('module\\ with\\ spaces', result.stdout)

    def test_interactive_probe_supports_prefixed_tool(self):
        args = argparse.Namespace(tool='scapy', input=[])
        with patch.object(pwn, 'installed_packages', return_value={'python-scapy'}), \
             patch.object(pwn, 'check_program'), patch.object(pwn.sys.stdin, 'isatty', return_value=True), \
             patch.object(pwn, 'show_tool_help'), patch('builtins.input', side_effect=[':probe', ':q']), \
             patch.object(pwn, 'run', return_value=0) as run:
            self.assertEqual(pwn.launch(args), 0)
            run.assert_called_once_with(['/usr/bin/bash', str(pwn.HERE / 'tool-help.sh'), 'python3', '-m', 'scapy'])

    def test_interactive_probe_is_explicit(self):
        args = argparse.Namespace(tool='nmap', input=[])
        with patch.object(pwn, 'installed_packages', return_value={'nmap'}), \
             patch.object(pwn, 'check_program'), patch.object(pwn.sys.stdin, 'isatty', return_value=True), \
             patch.object(pwn, 'show_tool_help'), patch('builtins.input', side_effect=[':probe', ':q']), \
             patch.object(pwn, 'run', return_value=0) as run:
            self.assertEqual(pwn.launch(args), 0)
            run.assert_called_once_with(['/usr/bin/bash', str(pwn.HERE / 'tool-help.sh'), 'nmap'])
