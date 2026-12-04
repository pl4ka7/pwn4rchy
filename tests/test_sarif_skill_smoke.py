"""Offline checks for the bundled SARIF skill's documented severity gate."""
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
RESOURCES = ROOT / '.agents/skills/sarif-parsing/resources'
spec = importlib.util.spec_from_file_location('pwn_sarif_helpers', RESOURCES / 'sarif_helpers.py')
helpers = importlib.util.module_from_spec(spec)
import sys
sys.modules[spec.name] = helpers
spec.loader.exec_module(helpers)


class SarifSkillSmokeTests(unittest.TestCase):
    def test_inherited_and_explicit_severity(self):
        fixtures = RESOURCES / 'fixtures'
        inherited = helpers.extract_findings(helpers.load_sarif(fixtures / 'codeql-no-level.sarif'))
        explicit = helpers.extract_findings(helpers.load_sarif(fixtures / 'levels-on-results.sarif'))
        self.assertEqual([finding.level for finding in inherited], ['error', 'warning', 'warning'])
        self.assertEqual([finding.level for finding in explicit], ['error', 'warning'])

    def test_documented_jq_and_python_agree(self):
        if not shutil.which('jq'):
            self.skipTest('jq is required to exercise the documented SARIF gate')
        reference = (RESOURCES / 'jq-queries.md').read_text()
        skill = (RESOURCES.parent / 'SKILL.md').read_text()
        pattern = re.compile(r"LEVEL_FN='\n(.*?)'\n", re.DOTALL)
        reference_match, skill_match = pattern.search(reference), pattern.search(skill)
        self.assertIsNotNone(reference_match)
        self.assertIsNotNone(skill_match)
        self.assertEqual(reference_match.group(1), skill_match.group(1))
        query = reference_match.group(1) + '[.runs[] as $run | $run.results[] | level($run)]'
        for name in ('codeql-no-level.sarif', 'levels-on-results.sarif'):
            path = RESOURCES / 'fixtures' / name
            result = subprocess.run(['jq', query, str(path)], capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(result.stdout),
                             [finding.level for finding in helpers.extract_findings(helpers.load_sarif(path))])
