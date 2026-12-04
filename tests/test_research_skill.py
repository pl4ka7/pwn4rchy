from argparse import Namespace
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "omarchy"))
import desktop
import install
from common import PwnError


class ResearchSkillTests(unittest.TestCase):
    def test_skill_is_available_in_the_generated_menu(self):
        rows = desktop.menu_rows({})
        self.assertIn("pwn4rchy.skills.vulnerability-research", rows)
        self.assertIn("vulnerability-research/SKILL.md", rows["pwn4rchy.skills.vulnerability-research"]["action"])

    def test_installer_plans_discovery_and_preserves_unmanaged_skill(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            options = Namespace(no_keybinding=True, no_bar=True)
            locations = {
                "HOME": root,
                "BIN": root / "bin/pwn",
                "RUNTIME": root / "runtime",
                "DATA": root / "data",
                "CONFIG": root / "config",
                "HONEYPOT_CONFIG": root / "honeypot.json",
            }
            with patch.multiple(install, **locations), patch.object(install, "desktop_plan"):
                plan = install.build_plan(options)
                target = root / ".agents/skills/vulnerability-research/SKILL.md"
                self.assertIn(target, plan.changes)
                self.assertIn(b"Pwn4rchy managed skill", plan.changes[target].after)
                target.parent.mkdir(parents=True)
                target.write_text("existing user-owned skill")
                with self.assertRaises(PwnError):
                    install.build_plan(options)
                self.assertEqual(target.read_text(), "existing user-owned skill")


if __name__ == "__main__":
    unittest.main()
