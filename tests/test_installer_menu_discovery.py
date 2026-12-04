import tempfile
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import common
import desktop
import install
import transaction


class InstallerMenuDiscoveryTests(unittest.TestCase):
    def test_post_package_discovery_updates_plan_and_retains_personal_entry(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'menu.jsonc'
            path.write_text('{\n "personal": {"label": "Keep"}\n}\n')
            prior = transaction.read_file(path)
            plan = transaction.FilePlan()
            plan.add(path, desktop.merge_menu(prior[0].decode()).encode(), prior=prior)
            with patch.object(install, 'MENU', path), \
                 patch.object(install, 'discovered_binaries', return_value=[('aircrack', 'airdecap-ng')]):
                install.update_planned_menu(plan, prior)
            data = plan.changes[path].after.decode()
            rows = desktop.parse_menu(data)
            self.assertEqual(rows['personal']['label'], 'Keep')
            self.assertIn('pwn4rchy.wireless.extra-aircrack.b' + 'airdecap-ng'.encode().hex(), rows)

    def test_menu_modified_during_packages_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'menu.jsonc'
            path.write_text('{}\n')
            prior = transaction.read_file(path)
            path.write_text('{"personal": {"label": "New"}}\n')
            plan = transaction.FilePlan()
            with patch.object(install, 'MENU', path), \
                 patch.object(install, 'discovered_binaries') as discover:
                with self.assertRaisesRegex(common.PwnError, 'Personal edits were preserved'):
                    install.update_planned_menu(plan, prior)
                discover.assert_not_called()
            self.assertIn('New', path.read_text())
            self.assertFalse(plan.changes)


if __name__ == '__main__':
    unittest.main()
