import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / 'omarchy/analysis-tool'


@unittest.skipUnless(shutil.which('jq'), 'SARIF summary requires jq')
class SarifSummaryTests(unittest.TestCase):
    def test_explicit_and_unresolved_level_are_not_conflated(self):
        report = {'version': '2.1.0', 'runs': [{
            'tool': {'driver': {'name': 'fixture', 'rules': [
                {'id': 'SYN-002', 'defaultConfiguration': {'level': 'error'}}]}},
            'results': [{'ruleId': 'SYN-001', 'level': 'error', 'message': {'text': 'one\ntwo'}},
                        {'ruleId': 'SYN-002', 'message': {'text': 'no explicit level'}}]}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'report.sarif'
            path.write_text(json.dumps(report))
            result = subprocess.run([str(TOOL), 'sarif-summary', str(path)], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('error  SYN-001', result.stdout)
        self.assertIn('one two', result.stdout)
        self.assertIn('non specificato  SYN-002', result.stdout)
        self.assertNotIn('warning  SYN-002', result.stdout)

    def test_missing_runs_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'invalid.sarif'
            path.write_text('{}')
            result = subprocess.run([str(TOOL), 'sarif-summary', str(path)], capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main()
