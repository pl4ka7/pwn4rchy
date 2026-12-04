import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import desktop
import pwn


class SkillStatusTests(unittest.TestCase):
    def test_comparison_reports_differences_without_modifying_user_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundled, found = root/'bundled', root/'found'
            (bundled/'scripts').mkdir(parents=True)
            (bundled/'SKILL.md').write_text('skill')
            (bundled/'scripts/tool.py').write_text('expected')
            self.assertEqual(pwn.skill_files_status(bundled, found), 'not found')
            found.mkdir()
            (found/'SKILL.md').write_text('skill')
            self.assertEqual(pwn.skill_files_status(bundled, found), 'incomplete')
            (found/'scripts').mkdir()
            resource = found/'scripts/tool.py'
            resource.write_text('expected')
            (found/'personal.txt').write_text('preserve')
            self.assertEqual(pwn.skill_files_status(bundled, found), 'bundled files match')
            resource.write_text('modified')
            self.assertEqual(pwn.skill_files_status(bundled, found), 'different')
            self.assertEqual(resource.read_text(), 'modified')
            self.assertEqual((found/'personal.txt').read_text(), 'preserve')

    def test_linked_skill_root_allowed_but_nested_links_not_followed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundled, actual, link = root/'bundled', root/'actual', root/'link'
            bundled.mkdir()
            actual.mkdir()
            (bundled/'SKILL.md').write_text('skill')
            (actual/'SKILL.md').write_text('skill')
            link.symlink_to(actual, target_is_directory=True)
            self.assertEqual(pwn.skill_files_status(bundled, link), 'bundled files match')
            (bundled/'resource').write_text('resource')
            (actual/'resource').symlink_to(bundled/'resource')
            self.assertEqual(pwn.skill_files_status(bundled, link), 'unverified link')

    def test_json_and_native_menu_expose_status(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(pwn, 'RUNTIME', Path(tmp)/'runtime'), \
             patch.object(pwn.Path, 'home', return_value=Path(tmp)), \
             patch.object(pwn, 'SKILLS', {'demo':'Demo'}), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(pwn.show_skills(argparse.Namespace(json=True)), 0)
        self.assertEqual(json.loads(output.getvalue())[0]['status'], 'bundled missing')
        self.assertIn('skills', desktop.menu_rows({})['pwn4rchy.skills.status']['action'])


if __name__ == '__main__':
    unittest.main()
