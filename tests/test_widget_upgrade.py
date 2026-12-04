from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import desktop
import transaction


class WidgetUpgradeTests(unittest.TestCase):
    def test_new_widget_file_added_only_with_recognized_baseline(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            stock = root / 'stock/widget'
            stock.mkdir(parents=True)
            for filename in ('manifest.json', 'BarWidget.qml'):
                (stock / filename).write_text('v1')
            with patch.object(desktop, 'OMARCHY_CONFIG', root / 'config'), \
                 patch.object(desktop, 'RUNTIME', root / 'runtime'), \
                 patch.object(transaction, 'STATE', root / 'state'):
                initial = transaction.FilePlan()
                desktop.add_widget_assets(initial, root / 'stock', install=True)
                initial.apply()
                (stock / 'New.qml').write_text('new resource')
                update = transaction.FilePlan()
                desktop.add_widget_assets(update, root / 'stock', install=False)
                update.apply()
                target = root / 'config/plugins/pwn4rchy.menu/New.qml'
                self.assertEqual(target.read_text(), 'new resource')
                target.unlink()
                repeat = transaction.FilePlan()
                desktop.add_widget_assets(repeat, root / 'stock', install=False)
                self.assertNotIn(target, repeat.changes)

    def test_new_widget_file_not_added_to_unrecognized_widget(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            stock, target = root / 'stock/widget', root / 'config/plugins/pwn4rchy.menu'
            stock.mkdir(parents=True)
            target.mkdir(parents=True)
            for filename in ('manifest.json', 'BarWidget.qml'):
                (stock / filename).write_text('same')
                (target / filename).write_text('same')
            (stock / 'New.qml').write_text('new')
            with patch.object(desktop, 'OMARCHY_CONFIG', root / 'config'), patch.object(desktop, 'RUNTIME', root / 'runtime'):
                plan = transaction.FilePlan()
                desktop.add_widget_assets(plan, root / 'stock', install=False)
                self.assertNotIn(target / 'New.qml', plan.changes)

    def test_existing_managed_widget_updates_without_activating_bar(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            stock = root / 'stock'
            (stock / 'widget').mkdir(parents=True)
            (stock / 'widget/manifest.json').write_text('v1 manifest')
            (stock / 'widget/BarWidget.qml').write_text('v1 qml')
            with patch.object(desktop, 'OMARCHY_CONFIG', root / 'config'), \
                 patch.object(desktop, 'RUNTIME', root / 'runtime'), \
                 patch.object(transaction, 'STATE', root / 'state'):
                empty = transaction.FilePlan()
                desktop.add_widget_assets(empty, stock, install=False)
                self.assertFalse(empty.changes)
                initial = transaction.FilePlan()
                desktop.add_widget_assets(initial, stock, install=True)
                initial.apply()
                target = root / 'config/plugins/pwn4rchy.menu'
                self.assertEqual((target / 'BarWidget.qml').read_text(), 'v1 qml')
                (stock / 'widget/manifest.json').write_text('v2 manifest')
                (stock / 'widget/BarWidget.qml').write_text('v2 qml')
                update = transaction.FilePlan()
                desktop.add_widget_assets(update, stock, install=False)
                update.apply()
                self.assertEqual((target / 'BarWidget.qml').read_text(), 'v2 qml')
                self.assertEqual((target / 'manifest.json').read_text(), 'v2 manifest')
                self.assertFalse((root / 'config/shell.json').exists())
                transaction.rollback()
                self.assertEqual((target / 'BarWidget.qml').read_text(), 'v1 qml')

    def test_personal_widget_edit_preserves_whole_component(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            stock, target, baseline = root / 'stock/widget', root / 'config/plugins/pwn4rchy.menu', root / 'runtime/widget-baseline'
            for path in (stock, target, baseline):
                path.mkdir(parents=True)
            for filename in ('manifest.json', 'BarWidget.qml'):
                (stock / filename).write_text('new')
                (target / filename).write_text('old')
                (baseline / filename).write_text('old')
            (target / 'BarWidget.qml').write_text('personal')
            with patch.object(desktop, 'OMARCHY_CONFIG', root / 'config'), patch.object(desktop, 'RUNTIME', root / 'runtime'):
                for install in (False, True):
                    plan = transaction.FilePlan()
                    desktop.add_widget_assets(plan, root / 'stock', install=install)
                    self.assertFalse(plan.changes)
            self.assertEqual((target / 'BarWidget.qml').read_text(), 'personal')
            self.assertEqual((target / 'manifest.json').read_text(), 'old')

    def test_unknown_legacy_and_symlink_are_not_replaced(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            stock, target = root / 'stock/widget', root / 'config/plugins/pwn4rchy.menu'
            stock.mkdir(parents=True)
            target.mkdir(parents=True)
            (stock / 'manifest.json').write_text('new')
            (target / 'manifest.json').write_text('unknown')
            with patch.object(desktop, 'OMARCHY_CONFIG', root / 'config'), patch.object(desktop, 'RUNTIME', root / 'runtime'):
                plan = transaction.FilePlan()
                desktop.add_widget_assets(plan, root / 'stock', install=False)
                self.assertFalse(plan.changes)
                (target / 'manifest.json').unlink()
                target.rmdir()
                target.symlink_to(root / 'elsewhere', target_is_directory=True)
                desktop.add_widget_assets(plan, root / 'stock', install=True)
                self.assertFalse(plan.changes)


if __name__ == '__main__':
    unittest.main()
