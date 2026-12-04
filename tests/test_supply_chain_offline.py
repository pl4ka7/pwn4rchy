"""Verify the bundled collector never uses credentials or network in offline mode."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / '.agents/skills/supply-chain-risk-auditor/scripts'
sys.path.insert(0, str(SCRIPTS))
import collect
import sources
from model import ReconciliationError


class SupplyChainOfflineTests(unittest.TestCase):
    def test_seeded_offline_cache_produces_report_without_helpers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / 'project'
            project.mkdir()
            (project / 'package.json').write_text(json.dumps({'dependencies': {'fixture': '1.0.0'}}))
            cache = root / 'cache'
            http = sources.Http(cache, offline=True)
            payload = {'queries': [{'package': {'ecosystem': 'npm', 'name': 'fixture'}, 'version': '1.0.0'}]}
            entries = [
                ('GET', 'https://registry.npmjs.org/fixture', '',
                 {'dist-tags': {'latest': '1.0.0'}, 'versions': {'1.0.0': {'dist': {}}},
                  'maintainers': [{'name': 'one'}, {'name': 'two'}]}),
                ('GET', 'https://api.npmjs.org/downloads/point/last-week/fixture', '', {'downloads': 12}),
                ('POST', 'https://api.osv.dev/v1/querybatch', json.dumps(payload, sort_keys=True), {'results': [{}]}),
            ]
            for method, url, body, data in entries:
                http._write_cache(http._path(method, url, body), data, 200)
            with patch.object(sources, 'gh_token', side_effect=AssertionError('unexpected credential access')), \
                 patch.object(sources.Http, '_open', side_effect=AssertionError('unexpected network')), \
                 patch.object(sources, 'detect_tools', return_value={'pip-audit': True}), \
                 patch.object(sources, 'pip_audit_vulnerable', side_effect=AssertionError('unexpected audit')), \
                 patch.object(sources, 'polite_pause'):
                artifact = collect.collect(project, cache, offline=True)
            self.assertEqual(artifact['coverage']['total_dependencies'], 1)
            self.assertIn('skipped in offline mode', ' '.join(artifact['notes']))

    def test_offline_never_calls_credentials_network_or_pip_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / 'project'
            project.mkdir()
            (project / 'package.json').write_text(json.dumps({'dependencies': {'fixture': '1.0.0'}}))
            with patch.object(sources, 'gh_token', side_effect=AssertionError('unexpected credential access')) as token, \
                 patch.object(sources.Http, '_open', side_effect=AssertionError('unexpected network')) as request, \
                 patch.object(sources, 'detect_tools', return_value={'pip-audit': True}), \
                 patch.object(sources, 'pip_audit_vulnerable', side_effect=AssertionError('unexpected audit')) as audit, \
                 patch.object(sources, 'polite_pause'):
                with self.assertRaisesRegex(ReconciliationError, 'measured nothing'):
                    collect.collect(project, root / 'empty-cache', offline=True)
                token.assert_not_called()
                request.assert_not_called()
                audit.assert_not_called()
                notes = collect._tooling_notes([], {}, offline=True)
                self.assertIn('skipped in offline mode', ' '.join(notes))

    def test_cli_defaults_offline_and_online_requires_explicit_flag(self):
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(collect, 'collect', return_value={'coverage': {'total_dependencies': 1}}) as invoke, \
             redirect_stdout(io.StringIO()):
            for extra, expected in (([], True), (['--offline'], True), (['--online'], False)):
                with self.subTest(extra=extra), patch.object(sys, 'argv', ['collect.py', tmp, *extra]):
                    self.assertEqual(collect.main(), 0)
                    self.assertEqual(invoke.call_args.kwargs['offline'], expected)

    def test_default_cli_does_not_run_external_helpers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / 'project'
            project.mkdir()
            (project / 'package.json').write_text(json.dumps({'dependencies': {'fixture': '1.0.0'}}))
            bindir = root / 'bin'
            bindir.mkdir()
            marker = root / 'external-helper-invoked'
            for name in ('gh', 'pip-audit'):
                path = bindir / name
                path.write_text('#!/bin/sh\ntouch "' + str(marker) + '"\nexit 0\n')
                path.chmod(0o755)
            env = {'PATH': str(bindir) + ':/usr/bin:/bin', 'HOME': tmp, 'LANG':'C.UTF-8'}
            result = subprocess.run([sys.executable, str(SCRIPTS/'collect.py'), str(project), '--cache', str(root/'cache')],
                                    env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('measured nothing', result.stderr)
            self.assertFalse(marker.exists())


if __name__ == '__main__':
    unittest.main()
